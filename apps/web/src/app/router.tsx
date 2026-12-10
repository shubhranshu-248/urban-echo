import { createBrowserRouter } from 'react-router'
import { ExplorePage } from '../features/explore/ExplorePage'
import { NotFoundPage } from './misc-pages'
import { Layout } from './Layout'
import { RequireAuth } from './RequireAuth'

// Each page beyond the map is its own chunk, so the first paint downloads only what
// it shows. Once the browser is idle every chunk is fetched, so later clicks don't wait.
const pages = {
  issue: () => import('../features/issue/IssuePage').then((m) => ({ Component: m.IssuePage })),
  dossier: () => import('../features/issue/DossierPage').then((m) => ({ Component: m.DossierPage })),
  login: () => import('../features/auth/LoginPage').then((m) => ({ Component: m.LoginPage })),
  register: () => import('../features/auth/RegisterPage').then((m) => ({ Component: m.RegisterPage })),
  report: () => import('../features/report/ReportPage').then((m) => ({ Component: m.ReportPage })),
  activity: () => import('../features/activity/ActivityPage').then((m) => ({ Component: m.ActivityPage })),
  insights: () => import('../features/insights/InsightsPage').then((m) => ({ Component: m.InsightsPage })),
  inbox: () => import('../features/inbox/InboxPage').then((m) => ({ Component: m.InboxPage })),
  places: () => import('../features/places/PlacesPage').then((m) => ({ Component: m.PlacesPage })),
  field: () => import('../features/field/FieldPage').then((m) => ({ Component: m.FieldPage })),
  transparency: () =>
    import('../features/transparency/TransparencyPage').then((m) => ({ Component: m.TransparencyPage })),
  embed: () => import('../features/transparency/EmbedPage').then((m) => ({ Component: m.EmbedPage })),
  circles: () => import('../features/circles/CirclesPage').then((m) => ({ Component: m.CirclesPage })),
  joinCircle: () => import('../features/circles/CirclesPage').then((m) => ({ Component: m.JoinCirclePage })),
  circle: () => import('../features/circles/CirclePage').then((m) => ({ Component: m.CirclePage })),
  developers: () =>
    import('../features/platform/DevelopersPage').then((m) => ({ Component: m.DevelopersPage })),
  workspace: () =>
    import('../features/workspace/WorkspacePage').then((m) => ({ Component: m.WorkspacePage })),
}

export function preloadPages() {
  for (const load of Object.values(pages)) void load()
}

export const router = createBrowserRouter([
  // Embeddable widget: no site chrome, safe to frame (see vercel.json).
  { path: '/embed', lazy: pages.embed },
  {
    path: '/',
    element: <Layout />,
    children: [
      { index: true, element: <ExplorePage /> },
      { path: 'issues/:id', lazy: pages.issue },
      { path: 'issues/:id/dossier', lazy: pages.dossier },
      { path: 'login', lazy: pages.login },
      { path: 'register', lazy: pages.register },
      {
        element: <RequireAuth />,
        children: [
          { path: 'report', lazy: pages.report },
          { path: 'activity', lazy: pages.activity },
          { path: 'inbox', lazy: pages.inbox },
          { path: 'places', lazy: pages.places },
          { path: 'circles', lazy: pages.circles },
          { path: 'circles/join', lazy: pages.joinCircle },
          { path: 'circles/:id', lazy: pages.circle },
        ],
      },
      { path: 'insights', lazy: pages.insights },
      { path: 'transparency', lazy: pages.transparency },
      { path: 'developers', lazy: pages.developers },
      {
        element: <RequireAuth roles={['moderator', 'partner', 'resolver', 'admin']} />,
        children: [{ path: 'workspace', lazy: pages.workspace }],
      },
      {
        element: <RequireAuth roles={['partner', 'resolver', 'admin']} />,
        children: [{ path: 'field', lazy: pages.field }],
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
