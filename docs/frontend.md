# Frontend (apps/web)

Next.js App Router + TypeScript + Tailwind. Auth token is stored client-side and
sent as a bearer token; the current user (`/api/v1/auth/me`) supplies `role` and
`realm`.

## Layouts (components/layouts)
- **PublicLayout** — `/` and `/login` (no auth).
- **PlatformLayout** — platform admin shell for `/platform/*`.
- **RcsystemLayout** — the RCSYSTEM / hotel dashboard shell for `/hotel/*`.
- **CleanerLayout** — minimal, mobile-first shell (top bar + bottom tab) for `/cleaner/*`.
- **PoliceLayout** — deliberately distinct shell for `/police/*`, marked as an
  isolated system. Never rendered for hotel users.

## Route guard (components/RouteGuard.tsx)
Each route group's `layout.tsx` wraps its pages in `RouteGuard allow={ROLES}`:
- `/platform/*` → platform_admin, system_admin
- `/hotel/*` → tenant_super_admin, admin, manager, reception (cleaner excluded)
- `/cleaner/*` → cleaner
- `/police/*` → police_admin, police_officer

Anonymous users are sent to `/login`; a signed-in user hitting an area their role
can't access is redirected to `roleHome(role)`. So a hotel user can never load the
police layout, and vice-versa.

## Navigation by role
`lib/auth.ts` defines nav items with per-item `roles`; `visibleNav` filters them,
so each user sees only the menu items they can use (e.g. Reception sees Check-in;
Reports is hidden from Reception; Minibar is hidden from Admin).

## Backend is the real boundary
These guards are convenience only. Every API endpoint independently enforces
role / realm / permission server-side, so bypassing the UI grants no access —
the frontend guard and the backend checks are defense in depth, not a substitute.

## Verification
`tsc --noEmit`, `next lint`, and `next build` all pass clean (20 routes).
Because the mounted output filesystem breaks npm's atomic renames, run
`npm install` in `apps/web` on a normal filesystem before `npm run dev`.
