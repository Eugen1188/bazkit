import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { LandingComponent } from './landing.component';

describe('LandingComponent', () => {
  let component: LandingComponent;
  let fixture: ComponentFixture<LandingComponent>;

  beforeEach(async () => {
    localStorage.clear();

    await TestBed.configureTestingModule({
      imports: [LandingComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(LandingComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  afterEach(() => localStorage.clear());

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('shows an authentication gate for protected previews', () => {
    component.openFeature(
      'Einkaufsliste',
      'Geschützter Bereich',
      '/main/shopping-list',
    );

    expect(component.activeGate?.returnUrl).toBe('/main/shopping-list');
  });

  it('shows a real preview instead of a login wall for feature cards', () => {
    component.openPreview('planner');
    fixture.detectChanges();

    const element: HTMLElement = fixture.nativeElement;
    expect(component.activePreview?.returnUrl).toBe('/main/weekly-planner');
    expect(element.querySelector('.preview-mock')).not.toBeNull();
    expect(element.textContent).toContain('Aktuelle Woche kostenlos');
  });

  it('closes the preview', () => {
    component.openPreview('shopping');
    component.closeGate();

    expect(component.activePreview).toBeNull();
  });
});
