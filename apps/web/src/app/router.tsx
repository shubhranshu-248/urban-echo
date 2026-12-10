import { createBrowserRouter } from 'react-router'
import { ActivityPage } from '../features/activity/ActivityPage'
import { LoginPage } from '../features/auth/LoginPage'
import { RegisterPage } from '../features/auth/RegisterPage'
import { ExplorePage } from '../features/explore/ExplorePage'
import { ComingSoonPage, NotFoundPage } from './misc-pages'
import { Layout } from './Layout'
import { RequireAuth } from './RequireAuth'

export const router = createBrowserRouter([
  {
    path: '/',
    element: <Layout />,
    children: [
      { index: true, element: <ExplorePage /> },
      { path: 'login', element: <LoginPage /> },
      { path: 'register', element: <RegisterPage /> },
      {
        element: <RequireAuth />,
        children: [
          { path: 'report', element: <ComingSoonPage titleKey="nav.report" /> },
          { path: 'activity', element: <ActivityPage /> },
        ],
      },
      { path: 'insights', element: <ComingSoonPage titleKey="nav.insights" /> },
      {
        element: <RequireAuth roles={['moderator', 'partner', 'resolver', 'admin']} />,
        children: [{ path: 'workspace', element: <ComingSoonPage titleKey="nav.workspace" /> }],
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
