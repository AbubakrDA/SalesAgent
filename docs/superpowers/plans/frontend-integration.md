# Frontend Integration Plan

## Overview
This document outlines the integration plan between the React/Vite frontend and the FastAPI backend, including type generation, API route alignment, authentication, real-time communication, and testing.

## (a) Generate TypeScript types from FastAPI /openapi.json

### Requirements
- Use OpenAPI specification to generate TypeScript types for API requests and responses
- Types should be generated at build time or as part of the development workflow
- Types should be consistent with the backend API contracts

### Implementation Steps
1. Ensure FastAPI generates and serves the OpenAPI specification at `/openapi.json` endpoint
2. Integrate `openapi-typescript` or similar tool in the Vite build process
3. Configure Vite to generate types during `npm run build` or as a separate script
4. Ensure generated types are placed in a dedicated directory (e.g., `src/types/api/`)

### Acceptance Criteria
- Types are generated automatically during the build process
- Generated types match the OpenAPI specification exactly
- Types are importable in the frontend codebase without manual updates
- No type errors in the frontend codebase after integration

## (b) Replace guessed routes in apps/web/src/api/http.ts with real API routes

### Current Backend Routes
The backend currently has the following routes (as observed):
- `GET /api/v1/tenants` - list tenants
- `GET /api/v1/tenants/{tenant_id}` - get tenant details
- `POST /api/v1/auth/login` - login endpoint returning JWT
- `GET /api/v1/products` - list products
- `GET /api/v1/products/{product_id}` - get product details
- `POST /api/v1/orders` - create order

### Routes Still Needed
- `GET /api/v1/tenants/{tenant_id}/products` - get products for a tenant
- `POST /api/v1/orders/{order_id}/pay` - process payment
- `GET /api/v1/auth/me` - get current user info
- WebSocket endpoint for chat (`/ws/chat`)

### Implementation Steps
1. Identify the current `http.ts` file in `apps/web/src/api/http.ts`
2. Replace guessed route definitions with actual route paths and methods
3. Update API client functions to use the correct routes
4. Ensure type safety by using generated types from step (a)

### Acceptance Criteria
- All API calls in `http.ts` use actual backend routes
- No guessed or placeholder routes remain
- All API responses are typed correctly using generated types
- API call functions are tested and pass

## (c) Login endpoint returning a signed JWT, kept in memory only

### Requirements
- Implement a login endpoint that authenticates the user and returns a signed JWT
- JWT should be signed using the project's secret key (HS256)
- JWT should contain tenant_id claim and be short-lived (e.g., 15 minutes)
- Token should be stored in memory (React context or state) only, not in localStorage
- Token should be sent in Authorization header for subsequent requests

### Implementation Steps
1. Add `/api/v1/auth/login` endpoint in FastAPI (already exists, needs JWT generation)
2. Modify login response to include signed JWT token
3. In frontend, create authentication context to store JWT in memory
3. Implement login form that calls the endpoint and stores token in memory
4. Ensure token is sent in Authorization header for all subsequent API calls

### Acceptance Criteria
- Login endpoint returns a valid JWT with tenant_id claim
- JWT is signed with project secret and has correct expiration
- Token is stored only in memory (React context/state) and not persisted
- All subsequent API calls include Authorization header with Bearer token
- Unauthorized requests are rejected with 401 status

## (d) WebSocket chat transport for apps/widget with tenant public key

### Requirements
- Implement WebSocket connection from frontend to backend for real-time chat
- Use tenant's public key (from verified JWT) for authentication
- Messages should be sent and received in real-time
- Chat interface should be integrated into the widget

### Implementation Steps
1. Add WebSocket endpoint in FastAPI (e.g., `/ws/chat`)
2. Authenticate WebSocket connections using JWT token from query string or header
3. Extract tenant public key from JWT and use for message signing/encryption
4. In frontend, create WebSocket connection using tenant public key
5. Implement chat UI components in `apps/widget/src/pages/Chat.tsx`
6. Handle connection lifecycle (connect, reconnect, disconnect)

### Acceptance Criteria
- WebSocket connection is established after authentication with tenant public key
- Messages are sent and received in real-time
- Chat interface is functional and integrated into the widget
- Connection is closed properly when user navigates away

## (e) One Playwright test for chat to Buy Now

### Test Scenario
- User logs in successfully and receives JWT
- User navigates to product page and clicks "Buy Now"
- User is taken to checkout flow
- User initiates chat with support representative
- Playwright test verifies the chat flow completes successfully

### Test Implementation Steps
1. Set up Playwright test environment in `apps/widget`
2. Write test that:
   - Logs in via API
   - Navigates to product page
   - Clicks "Buy Now"
   - Opens chat widget
   - Sends a message
   - Verifies response
3. Configure test to run in headless mode
4. Ensure test is isolated and does not depend on external state

### Acceptance Criteria
- Playwright test runs successfully in CI/CD pipeline
- Test verifies all steps of the chat-to-buy flow
- Test fails if any step is missing or fails
- Test runs in under 2 minutes

---

*Document Version: 1.0*  
*Last Updated: 2026-12-30*  
*Owner: Frontend Team*