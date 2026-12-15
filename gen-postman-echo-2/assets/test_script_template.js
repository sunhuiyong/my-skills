// ==============================================
// Test Script Templates for Different Scenarios
// ==============================================

// ============================================
// SUCCESS CASES (200/201) - Always test these
// ============================================

// GET - List with data
pm.test("Status code is 200", function () {
    pm.response.to.have.status(200);
});
pm.test("Response is array with items", function () {
    const data = pm.response.json();
    pm.expect(data).to.be.an('array').that.is.not.empty;
});

// GET - Empty list
pm.test("Status code is 200", function () {
    pm.response.to.have.status(200);
});
pm.test("Response is empty array", function () {
    pm.expect(pm.response.json()).to.be.an('array').that.is.empty;
});

// POST - Success
pm.test("Status code is 201", function () {
    pm.response.to.have.status(201);
});
pm.test("Response has ID", function () {
    const data = pm.response.json();
    pm.expect(data).to.have.property('id');
});

// GET by ID - Found
pm.test("Status code is 200", function () {
    pm.response.to.have.status(200);
});
pm.test("Response has expected ID", function () {
    pm.expect(pm.response.json().id).to.exist;
});

// PUT - Success
pm.test("Status code is 200", function () {
    pm.response.to.have.status(200);
});

// DELETE - Success
pm.test("Status code is 204", function () {
    pm.response.to.have.status(204);
});

// ============================================
// NOT FOUND (404) - Always test these
// ============================================

// Resource not found
pm.test("Status code is 404", function () {
    pm.response.to.have.status(404);
});
pm.test("Error indicates not found", function () {
    const data = pm.response.json();
    pm.expect(data.error).to.exist;
});

// ============================================
// OTHER STATUS CODES - Only when explicitly requested
// ============================================

// 400 Bad Request - Validation errors
pm.test("Status code is 400", function () {
    pm.response.to.have.status(400);
});
pm.test("Error indicates validation error", function () {
    const data = pm.response.json();
    pm.expect(data.error).to.exist;
});

// 401 Unauthorized - Missing/invalid authentication
pm.test("Status code is 401", function () {
    pm.response.to.have.status(401);
});

// 403 Forbidden - Insufficient permissions
pm.test("Status code is 403", function () {
    pm.response.to.have.status(403);
});

// 409 Conflict - Duplicate resources
pm.test("Status code is 409", function () {
    pm.response.to.have.status(409);
});

// GENERAL HELPERS
// ==============================================

// Check response time
pm.test("Response time is reasonable", function () {
    pm.expect(pm.response.responseTime).to.be.below(1000);
});

// Validate JSON response
pm.test("Response is JSON", function () {
    pm.response.to.be.json;
});

// Validate response structure
pm.test("Response has correct structure", function () {
    const data = pm.response.json();
    pm.expect(data).to.be.an('object');
    pm.expect(data.id).to.be.a('number');
    pm.expect(data.name).to.be.a('string');
});

