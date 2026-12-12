import {
  Routes
} from '@angular/router';

import {
  LoginComponent
} from './login/login.component';

import {
  LandingComponent
} from './landing/landing.component';

import {
  RegisterComponent
} from './register/register.component';

import {
  MainComponent
} from './main/main.component';

import {
  HomeComponent
} from './home/home.component';

import {
  SavedListComponent
} from './saved-list/saved-list.component';

import {
  ShoppingListComponent
} from './shopping-list/shopping-list.component';

import {
  RecipeListComponent
} from './recipe-list/recipe-list.component';

import {
  SettingsComponent
} from './settings/settings.component';

import {
  CreateListComponent
} from './saved-list/create-list/create-list.component';

import {
  authGuard
} from './guards/auth.guard';

import {
  CancellationPageComponent
} from './cancellation/cancellation-page.component';

import {
  PremiumPageComponent
} from './premium/premium-page.component';

import {
  StaffPageComponent
} from './staff/staff-page.component';

import {
  CommunityProfileComponent
} from './community/community-profile/community-profile.component';

import {
  FriendsPageComponent
} from './friends/friends-page.component';
import { FriendChatComponent } from './friends/friend-chat/friend-chat.component';
import { OnboardingComponent } from './onboarding/onboarding.component';
import { QuickRecipeComponent } from './recipe-list/quick-recipe/quick-recipe.component';

import {
  WithdrawalPageComponent
} from './withdrawal/withdrawal-page.component';

import {
  SavedListEditComponent
} from './saved-list/saved-list-edit/saved-list-edit.component';

import {
  CreateRecipeComponent
} from './recipe-list/create-recipe/create-recipe.component';

import {
  RecipeDetailComponent
} from './recipe-list/recipe-detail/recipe-detail.component';

import {
  EditRecipeComponent
} from './recipe-list/edit-recipe/edit-recipe.component';

import {
  GenerateRecipeComponent
} from './recipe-list/generate-recipe/generate-recipe.component';

import {
  CommunityComponent
} from './community/community.component';

import {
  CommunityDetailComponent
} from './community/community-detail/community-detail.component';

import {
  WeeklyPlannerComponent
} from './weekly-planner/weekly-planner.component';

import {
  LegalPageComponent
} from './legal/legal-page.component';

import {
  VerifyEmailComponent
} from './verify-email/verify-email.component';

import {
  PasswordResetComponent
} from './password-reset/password-reset.component';

import {
  SavedListInviteComponent
} from './saved-list/saved-list-invite/saved-list-invite.component';

export const routes:
  Routes = [

    {
      path: '',
      component: LandingComponent
    },

    {
      path: 'login',
      component: LoginComponent
    },

    {
      path: 'register',
      component: RegisterComponent
    },

    {
      path: 'verify-email',
      component: VerifyEmailComponent
    },

    {
      path: 'passwort-zuruecksetzen',
      component: PasswordResetComponent
    },

    {
      path: 'invite/:token',
      component: SavedListInviteComponent
    },

    {
      path: 'impressum',
      component: LegalPageComponent,
      data: { legalPage: 'impressum' }
    },

    {
      path: 'datenschutz',
      component: LegalPageComponent,
      data: { legalPage: 'datenschutz' }
    },

    {
      path: 'agb',
      component: LegalPageComponent,
      data: { legalPage: 'agb' }
    },
    {
      path: 'kuendigen',
      component: CancellationPageComponent
    },
    {
      path: 'widerrufen',
      component: WithdrawalPageComponent
    },

    {
      path: 'main',

      component:
        MainComponent,

      canActivate: [
        authGuard
      ],

      children: [

        {
          path: 'home',
          component: HomeComponent
        },

        {
          path: 'saved-list/create',
          component: CreateListComponent
        },

        {
          path: 'saved-list/:id/edit',
          component: SavedListEditComponent
        },

        {
          // Jede Liste nutzt dieselbe Ansicht wie die Einkaufsliste.
          path: 'saved-list/:id',
          component: ShoppingListComponent
        },

        {
          // "Meine Listen" ist in "Einkauf" aufgegangen.
          path: 'saved-list',
          pathMatch: 'full',
          redirectTo: 'shopping-list'
        },

        {
          // Einkauf: alle Listen auf einen Blick, jede mit eigenen Mitgliedern.
          path: 'shopping-list',
          component: SavedListComponent
        },

        {
          path: 'recipe-list/create',
          component: QuickRecipeComponent
        },

        {
          path: 'recipe-list/create/details',
          component: CreateRecipeComponent
        },

        {
          path: 'recipe-list/ai',
          component: GenerateRecipeComponent
        },

        {
          path: 'recipe-list/:id/edit',
          component: EditRecipeComponent
        },

        {
          path: 'recipe-list/:id',
          component: RecipeDetailComponent
        },

        {
          path: 'recipe-list',
          component: RecipeListComponent
        },

        {
          path: 'community/nutzer/:id',
          component: CommunityProfileComponent
        },

        {
          path: 'community/:id',
          component: CommunityDetailComponent
        },

        {
          path: 'community',
          component: CommunityComponent
        },

        {
          path: 'settings',
          component: SettingsComponent
        },
        {
          path: 'premium',
          component: PremiumPageComponent
        },
        {
          path: 'verwaltung',
          component: StaffPageComponent
        },
        {
          path: 'freunde',
          component: FriendsPageComponent
        },

        {
          path: 'freunde/:id',
          component: FriendChatComponent
        },

        {
          path: 'start',
          component: OnboardingComponent
        },

        {
          path:
            'weekly-planner',
          component: WeeklyPlannerComponent
        },

        {
          path: '',
          redirectTo: 'home',
          pathMatch: 'full'
        }

      ]
    },

    // Unbekannte Adressen (z. B. Bot-Anfragen wie /Login.php) führen zur
    // Startseite statt zu einem Router-Fehler.
    {
      path: '**',
      redirectTo: ''
    }

  ];
