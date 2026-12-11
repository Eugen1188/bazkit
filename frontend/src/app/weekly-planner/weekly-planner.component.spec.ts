import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Observable, of, throwError } from 'rxjs';

import { PremiumService } from '../services/premium.service';
import { RecipeService } from '../services/recipe.service';
import { WeeklyPlannerService } from '../services/weekly-planner.service';
import { WeeklyPlannerComponent } from './weekly-planner.component';

describe('WeeklyPlannerComponent', () => {
  let component: WeeklyPlannerComponent;
  let fixture: ComponentFixture<WeeklyPlannerComponent>;
  let premium: { hasPremium: boolean; ensureLoaded: () => void; check: () => Observable<boolean> };
  let plannerService: { getEntries: jasmine.Spy };

  beforeEach(async () => {
    premium = { hasPremium: true, ensureLoaded: () => undefined, check: () => of(premium.hasPremium) };
    plannerService = { getEntries: jasmine.createSpy('getEntries').and.returnValue(of([])) };

    await TestBed.configureTestingModule({
      imports: [WeeklyPlannerComponent],
      providers: [
        provideRouter([]),
        {
          provide: RecipeService,
          useValue: { getRecipeSummaries: () => of([]) }
        },
        { provide: WeeklyPlannerService, useValue: plannerService },
        { provide: PremiumService, useValue: premium }
      ]
    })
    .compileComponents();

    fixture = TestBed.createComponent(WeeklyPlannerComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('lets premium accounts change the week', () => {
    const weekBefore = component.weekStart.getTime();

    component.nextWeek();

    expect(component.weekStart.getTime()).not.toBe(weekBefore);
  });

  it('lets basic accounts use the current week', () => {
    premium.hasPremium = false;
    plannerService.getEntries.calls.reset();
    component.goToCurrentWeek();
    fixture.detectChanges();

    const element: HTMLElement = fixture.nativeElement;
    expect(plannerService.getEntries).toHaveBeenCalled();
    expect(element.querySelector('.planner-premium-teaser')).toBeNull();
    expect(element.querySelector('.week-toolbar')).not.toBeNull();
  });

  it('shows the premium teaser for other weeks on basic accounts', () => {
    premium.hasPremium = false;
    plannerService.getEntries.calls.reset();
    component.nextWeek();
    fixture.detectChanges();

    const element: HTMLElement = fixture.nativeElement;
    expect(plannerService.getEntries).not.toHaveBeenCalled();
    expect(element.querySelector('.planner-premium-teaser')).not.toBeNull();
    expect(element.querySelector('.week-toolbar')).not.toBeNull();
  });

  it('returns from a locked week to the current week', () => {
    premium.hasPremium = false;
    component.nextWeek();
    fixture.detectChanges();

    component.goToCurrentWeek();
    fixture.detectChanges();

    expect(component.isCurrentWeek).toBeTrue();
    expect(fixture.nativeElement.querySelector('.planner-premium-teaser')).toBeNull();
  });

  it('switches to the teaser when the server reports premium_required', () => {
    plannerService.getEntries.and.returnValue(
      throwError(() => ({ status: 403, error: { code: 'premium_required' } }))
    );
    component.nextWeek();
    fixture.detectChanges();

    expect(component.plannerLocked).toBeTrue();
    expect(component.feedbackMessage).toBe('');
    expect(fixture.nativeElement.querySelector('.planner-premium-teaser')).not.toBeNull();
  });
});
