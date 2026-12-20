import { v1Auth } from './api'

/** Sign out everywhere this browser is signed in, then go to the login page. */
export const auth = {
  logout: async () => {
    try {
      await v1Auth.logout()
    } finally {
      window.location.href = '/login'
    }
  },
}
