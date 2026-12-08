import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { PremiumService } from '../services/premium.service';
import { RecipeService } from '../services/recipe.service';
import { WeeklyPlannerService } from '../services/weekly-planner.service';
import { WeeklyPlannerComponent } from './weekly-planner.component';

describe('WeeklyPlannerComponent', () => {
  let component: WeeklyPlannerComponent;
  let fixture: ComponentFixture<WeeklyPlannerComponent>;
  let premium: { hasPremium: boolean; ensureLoaded: () => void };
  let plannerService: { getEntries: jasmine.Spy };

  beforeEach(async () => {
    premium = { hasPremium: true, ensureLoaded: () => undefined };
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

  it('keeps basic accounts in the current week', () => {
    premium.hasPremium = false;
    const weekBefore = component.weekStart.getTime();

    component.nextWeek();

    expect(component.weekStart.getTime()).toBe(weekBefore);
    expect(component.feedbackMessage).toContain('Premium');
  });

  it('lets premium accounts change the week', () => {
    const weekBefore = component.weekStart.getTime();

    component.nextWeek();

    expect(component.weekStart.getTime()).not.toBe(weekBefore);
  });

  it('shows a premium lock instead of protein for basic accounts', () => {
    premium.hasPremium = false;
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('app-premium-lock')).not.toBeNull();
  });
});
