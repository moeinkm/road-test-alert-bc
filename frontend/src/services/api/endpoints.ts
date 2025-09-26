export const API_ENDPOINTS = {
  auth: {
    signIn: '/api/v1/auth/signin',
    signup: '/api/v1/auth/signup',
    refresh: '/api/v1/auth/refresh',
  },
  centers: {
    list: '/api/v1/centers',
  },
  lead: {
    submit: '/api/v1/lead/submit',
  },
  packages: {
    list: '/api/v1/packages',
  },
  subscriptions: {
    create: '/api/v1/subscriptions',
    active: '/api/v1/subscriptions/active',
    startTrial: '/api/v1/subscriptions/start-trial',
    history: '/api/v1/subscriptions/history',
    payments: '/api/v1/subscriptions/payments',
    subscriptionPayments: (id: number) => `/api/v1/subscriptions/${id}/payments`,
    cancel: (id: number) => `/api/v1/subscriptions/${id}`,
  },
} as const;