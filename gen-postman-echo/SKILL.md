---
name: gen-postman-echo
description: Generate Postman test cases from Go Echo API routes. Create 2-3 test requests per endpoint covering success (200) and not found (404) scenarios. Only test other status codes when explicitly requested. Use when creating Postman requests from Echo routes.
---

# gen-postman-echo

Generate Postman test cases from Go Echo API routes - focusing on success (200) and not found (404) scenarios.

## Overview

This skill helps you create Postman test coverage from Go Echo API routes. For each endpoint, create **2-3 requests** by default:

- ✅ Success case (200) - Happy path with valid data
- 🔍 Not found (404) - Non-existent resources
- **Other status codes** (400, 401, 403, 409) - Only test when explicitly requested

## Prerequisites

1. `POSTMAN_API_KEY` environment variable configured
2. Postman workspace and collection created
3. `@postman/postman-mcp-server` MCP server available

## CSRF Protection

If your API routes use CSRF middleware, you need to fetch a CSRF token before each request.

**When CSRF is required**, ask the user for:

1. **CSRF path** - API endpoint to get CSRF cookie (e.g., `/wgapi/livenc/liveweb/csrfApi/getCsrfCookie`)
2. **Cookie name** - Name of the CSRF cookie (e.g., `dyv_csrf_cookie_name`)
3. **Token name** - Form field name for the token (e.g., `csrf_test_name`)

**Then add to the request's Pre-request Script:**

```javascript
// Copy the CSRF utility from assets/csrf_template.js, then use it:
utils.update_web_csrf(
  pm,
  "/wgapi/livenc/liveweb/csrfApi/getCsrfCookie",
  "dyv_csrf_cookie_name",
  "csrf_test_name",
);
```

See `assets/csrf_template.js` for the complete CSRF utility function.

## Your Route Pattern

For routes like this in your codebase:

```go
func (h *GroupHandler) RegisterRoutes(r *echo.Group) {
	r.GET("", h.List)     // Empty string inherits group path
	r.POST("", h.Create)
}

// Elsewhere:
groupGroup := api.Group("/api/v1/groups")
groupHandler.RegisterRoutes(groupGroup)
```

Expected Postman requests (2-3 per endpoint):

- `List - 成功获取分组列表` (returns 200, array of groups)
- `List - 空列表` (returns 200, empty array)
- `Create - 成功创建分组` (returns 201, created group)
- `Get - 成功获取分组详情` (returns 200, group details)
- `Get - 分组不存在` (returns 404)

## Automated Workflow

### Step 1: Analyze Route Files

**Automatically extract routes from Go files:**

1. **Find route files** using grep/glob - Search for files containing `RegisterRoutes`, `echo.Group`, or route registration patterns
2. **Parse route information** from code:
   - HTTP method (GET, POST, PUT, DELETE)
   - Handler method name (e.g., `h.List`, `h.Create`)
   - Route path patterns
   - Group path (from `Group("/api/v1/...")`)
3. **Infer handler struct name** from variable names (e.g., `groupHandler` → `GroupHandler`)

**Do not ask the user for route information** - extract it from code automatically.

### Step 2: Confirm Postman Setup

Before creating requests, confirm with the user:

1. **Workspace**: Which workspace to use (get list with `postman-api-mcp_getWorkspaces`)
2. **Collection**: Which collection to use (get list with `postman-api-mcp_getCollections`)
3. **Base URL Environment Variable**:
   - Get environments with `postman-api-mcp_getEnvironments` (filtered by workspace)
   - Check if any environment has a `baseUrl` variable
   - Ask user:
     - If existing `baseUrl` found: "Found baseUrl in environment '{env-name}'. Use this or specify a different URL?"
     - If no `baseUrl` found: "No baseUrl found. Enter base URL (e.g., http://localhost:8080) or create environment variable?"
   - Options:
     - Use existing environment variable (if found)
     - Create new environment with `baseUrl` variable using `postman-api-mcp_createEnvironment`
     - Use literal URL (not recommended - harder to change later)
   - **Store the baseUrl value** to use in request URLs
4. **Directory/Folder**:
   - Get existing folders with `postman-api-mcp_getCollection`
   - Ask: "Use existing folder or create new one?"
   - If new: Ask for folder name (suggest using handler struct name, e.g., "Group API")
   - If existing: Show list and let user choose

### Step 3: For Each Route, Create Multiple Test Scenarios

**IMPORTANT**: Postman MCP does not support adding scripts during request creation. You must:

1. Create the request using `postman-api-mcp_createCollectionRequest`
2. Generate test scripts to a local file (in session workspace or tmp directory)
3. Prompt user to manually copy scripts to Postman

For each endpoint, create **separate requests** for different test cases using `postman-api-mcp_createCollectionRequest`:

**Success Case:**

```json
{
  "collectionId": "your-collection-id",
  "name": "List - 成功获取分组列表",
  "method": "GET",
  "url": "{{baseUrl}}/api/v1/groups",
  "description": "获取所有分组，返回数组"
}
```

**Not Found Case:**

```json
{
  "collectionId": "your-collection-id",
  "name": "Get - 分组不存在",
  "method": "GET",
  "url": "{{baseUrl}}/api/v1/groups/99999",
  "description": "获取不存在的分组"
}
```

### Step 4: Generate Test Scripts Locally

**IMPORTANT**: After creating requests, generate test scripts to local files based on `assets/test_script_template.js`:

1. Create one `.js` file per request in session workspace
2. Name files clearly: `{request-name}-test.js` (e.g., `storehome-success-test.js`)
3. Include only the relevant test script content (no wrapping code)

**Example - Success case (200):**

```javascript
pm.test("Status code is 200", function () {
  pm.response.to.have.status(200);
});

pm.test("Response is JSON", function () {
  pm.response.to.be.json;
});

pm.test("Response has expected data", function () {
  const jsonData = pm.response.json();
  pm.expect(jsonData).to.be.an("object");
});
```

**Example - Not Found (404):**

```javascript
pm.test("Status code is 404", function () {
  pm.response.to.have.status(404);
});

pm.test("Response is JSON", function () {
  pm.response.to.be.json;
});
```

**Example - Validation Error (expects 200 with error code in body):**

```javascript
pm.test("Status code is 200", function () {
  pm.response.to.have.status(200);
});

pm.test("Response contains error code", function () {
  const jsonData = pm.response.json();
  pm.expect(jsonData.code).to.exist;
  pm.expect(jsonData.code).to.not.equal(0);
});
```

### Step 5: Provide Manual Setup Instructions

After generating script files, provide the user with clear instructions:

```
📝 Test scripts generated! To add them to Postman:

For each request:
1. Open Postman and navigate to your collection
2. Click on the request: "{request-name}"
3. Click the "Tests" tab (next to "Pre-request Script")
4. Copy the content from: {path-to-script-file}
5. Paste into the Tests editor
6. Save (Cmd+S / Ctrl+S)

Generated files:
- {file-1-path}
- {file-2-path}
- ...
```

**For CSRF-protected requests**, also generate a pre-request script file with the CSRF utility (from `assets/csrf_template.js`) and instruct user to:

1. Click the "Pre-request Script" tab
2. Paste the generated pre-request script
3. Save

```

## Common MCP Commands

### Get Workspace ID
```

Use: postman-api-mcp_getWorkspaces

```

### Get Collection ID
```

Use: postman-api-mcp_getCollections
Parameters: { "workspace": "workspace-id" }

```

### Create Request
```

Use: postman-api-mcp_createCollectionRequest
Parameters: {
"collectionId": "collection-id",
"name": "Request Name",
"method": "GET",
"url": "{{baseUrl}}/path"
}

````

## Folder/Directory Organization

**Always organize requests into folders** for better structure:

1. Get existing folders from collection structure
2. Ask user: "Use existing folder or create new one?"
3. If creating new folder, suggest handler-based name (e.g., "Group API", "User API")
4. Use `folderId` parameter when creating requests to place them in the chosen folder

**Do not create requests at collection root** unless user explicitly requests flat structure.

## Examples

See `assets/` directory:
- `route_template.json` - Template for describing your routes
- `test_script_template.js` - Common test script patterns
- `csrf_template.js` - CSRF token utility for protected endpoints
- `sample_routes.json` - Example from your codebase

## Usage Modes

This skill supports extracting routes from:
- **Single file**: Review one Go file at a time
- **Multiple files**: Review several related Go files
- **Directory**: Review all Go files in a controller directory

The extraction process is automatic unless no results are found - review the files and populate your route JSON accordingly.

## Test Coverage Strategy

By default, create requests for:

1. **Success scenarios (200/201)** - Happy path with valid data
2. **Not found cases (404)** - Non-existent IDs

Only test additional status codes when explicitly requested:
- **400 Bad Request** - Validation errors, missing fields
- **401 Unauthorized** - Missing/invalid authentication
- **403 Forbidden** - Insufficient permissions
- **409 Conflict** - Duplicate entries

## Naming Convention

Use handler name (without struct prefix) + Chinese business description:
- `List - 成功获取列表`
- `List - 空列表`
- `Get - 成功获取详情`
- `Get - 资源不存在`
- `Create - 成功创建`
- `Update - 资源不存在`
- `Delete - 成功删除`

**Format:** `{HandlerMethodName} - {中文业务说明}`

Example: For `GroupHandler.List`, use `List - 成功获取分组列表`

## Tips

1. Create **2-3 test cases per endpoint** (success + not found)
2. Use variables like `{{baseUrl}}` for flexibility
3. Organize by endpoint in folders (e.g., "Groups" folder with all group test cases)
4. Only add validation/auth tests (400, 401, 403, 409) when explicitly requested
5. Use Postman's pre-request scripts to set up test data when needed

## Test Scenarios by Endpoint Type

### List Endpoint (GET)

**Success - Has Data:**
```javascript
pm.test("Status code is 200", function () {
    pm.response.to.have.status(200);
});
pm.test("Response is array with items", function () {
    const data = pm.response.json();
    pm.expect(data).to.be.an('array').that.is.not.empty;
});
````

**Success - Empty List:**

```javascript
pm.test("Status code is 200", function () {
  pm.response.to.have.status(200);
});
pm.test("Response is empty array", function () {
  pm.expect(pm.response.json()).to.be.an("array").that.is.empty;
});
```

### Get By ID (GET /:id)

**Success - Found:**

```javascript
pm.test("Status code is 200", function () {
  pm.response.to.have.status(200);
});
pm.test("Response has expected ID", function () {
  pm.expect(pm.response.json().id).to.exist;
});
```

**Not Found:**

```javascript
pm.test("Status code is 404", function () {
  pm.response.to.have.status(404);
});
```

### Create Endpoint (POST)

**Success:**

```javascript
pm.test("Status code is 201", function () {
  pm.response.to.have.status(201);
});
pm.test("Response has ID", function () {
  pm.expect(pm.response.json()).to.have.property("id");
});
```

### Update Endpoint (PUT /:id)

**Success:**

```javascript
pm.test("Status code is 200", function () {
  pm.response.to.have.status(200);
});
```

**Not Found:**

```javascript
pm.test("Status code is 404", function () {
  pm.response.to.have.status(404);
});
```

### Delete Endpoint (DELETE /:id)

**Success:**

```javascript
pm.test("Status code is 204", function () {
  pm.response.to.have.status(204);
});
```

**Not Found:**

```javascript
pm.test("Status code is 404", function () {
  pm.response.to.have.status(404);
});
```
