// Global type declarations for Cypress
declare global {
  namespace Cypress {
    interface Chainable {
      /**
       * Custom command for login
       */
      login(email: string, password: string): Chainable<Element>;
      
      /**
       * Custom command for API mocking
       */
      mockApiResponse(endpoint: string, response: any): Chainable<Element>;
    }
  }

  // Mocha/Jest globals for Cypress
  function describe(description: string, fn: () => void): void;
  function it(description: string, fn: () => void): void;
  function beforeEach(fn: () => void): void;
  function afterEach(fn: () => void): void;
  
  // Cypress globals
  const cy: typeof import('cypress').Cy;
  const expect: typeof import('chai').expect;
}

export {};
