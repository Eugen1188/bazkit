import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';

import { StaffService, StaffStats } from '../services/staff.service';
import { StaffPageComponent } from './staff-page.component';

const stats: StaffStats = {
  users: {
    total: 12, verified: 10, blocked: 1, new_7_days: 3, new_30_days: 8, active_30_days: 9,
    signups_last_14_days: Array.from({ length: 14 }, (_, index) => ({ date: `2026-12-${10 + index}`, count: index % 3 })),
  },
  premium: { subscriptions: 2, promo_codes: 1, manual: 0, renewing: 2 },
  content: { recipes: 40, recipes_with_image: 12, avatars: 3, community_posts: 5, community_comments: 9, open_reports: 1 },
  ai: { generations_this_month: 25 },
};

describe('StaffPageComponent', () => {
  let fixture: ComponentFixture<StaffPageComponent>;
  let staff: jasmine.SpyObj<StaffService>;

  async function create(): Promise<void> {
    await TestBed.configureTestingModule({
      imports: [StaffPageComponent],
      providers: [provideRouter([]), { provide: StaffService, useValue: staff }],
    }).compileComponents();
    fixture = TestBed.createComponent(StaffPageComponent);
    fixture.detectChanges();
  }

  beforeEach(() => {
    staff = jasmine.createSpyObj<StaffService>('StaffService', ['stats', 'users']);
  });

  it('shows the key numbers', async () => {
    staff.stats.and.returnValue(of(stats));
    await create();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Nutzer gesamt');
    expect(text).toContain('12');
    expect(fixture.nativeElement.querySelectorAll('.bar').length).toBe(14);
  });

  it('shows a no-access state for normal accounts', async () => {
    staff.stats.and.returnValue(throwError(() => ({ status: 403 })));
    await create();
    expect(fixture.componentInstance.forbidden).toBeTrue();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Kein Zugriff');
  });
});
