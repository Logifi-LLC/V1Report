/** @type {import('@playwright/test').PlaywrightTestConfig} */
const config = {
  testDir: '.',
  testMatch: /test_.*\.spec\.mjs$/,
  timeout: 60000,
  retries: process.env.CI ? 1 : 0,
  use: {
    baseURL: 'http://127.0.0.1:3000',
    headless: true,
  },
  webServer: {
    command: 'npm run start --prefix site',
    url: 'http://127.0.0.1:3000',
    reuseExistingServer: !process.env.CI,
    timeout: 120000,
  },
  projects: [
    {
      name: 'default',
      use: { timezoneId: 'UTC' },
    },
    {
      name: 'indianapolis',
      use: { timezoneId: 'America/Indiana/Indianapolis' },
      testMatch: /test_history_chart_tz\.spec\.mjs$/,
    },
    {
      name: 'los-angeles',
      use: { timezoneId: 'America/Los_Angeles' },
      testMatch: /test_history_chart_tz\.spec\.mjs$/,
    },
  ],
};

export default config;
