---
description: Run backend and frontend tests
---

# Run Tests

This workflow runs the test suites for both the backend (Pytest) and frontend (Jest/Vitest).

## Backend Tests

1. Navigate to the backend directory:
   ```bash
   cd backend
   ```

2. Run pytest:
   ```bash
   python -m pytest
   ```

## Frontend Tests

1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```

2. Run the test script:
   ```bash
   npm test -- --watchAll=false
   ```
   
   Note: If you encounter issues with `import.meta` or other ESM features, ensure `tsconfig.test.json` represents the correct configuration for Jest.

// turbo-all
