#!/bin/bash
# ==================================================================
# UniEvent Quick Test Script
# ==================================================================
# Tests the application endpoints and verifies basic functionality
#
# Usage:
#   bash test-app.sh [base_url]
#
# Examples:
#   bash test-app.sh                          # Tests localhost:5000
#   bash test-app.sh http://localhost:5000    # Tests specific URL
#   bash test-app.sh http://your-alb-dns.com  # Tests ALB
# ==================================================================

set -e

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Base URL (default to localhost)
BASE_URL="${1:-http://localhost:5000}"

echo "========================================"
echo "UniEvent Application Test"
echo "========================================"
echo "Testing: $BASE_URL"
echo ""

# ==================================================================
# Test Functions
# ==================================================================

test_endpoint() {
    local name="$1"
    local url="$2"
    local expected_code="${3:-200}"
    
    echo -n "Testing $name... "
    
    response=$(curl -s -w "\n%{http_code}" "$url" 2>&1)
    http_code=$(echo "$response" | tail -n 1)
    body=$(echo "$response" | sed '$d')
    
    if [ "$http_code" = "$expected_code" ]; then
        echo -e "${GREEN}✓ PASS${NC} (HTTP $http_code)"
        return 0
    else
        echo -e "${RED}✗ FAIL${NC} (HTTP $http_code, expected $expected_code)"
        echo "  Response: ${body:0:100}..."
        return 1
    fi
}

test_json_response() {
    local name="$1"
    local url="$2"
    local expected_field="$3"
    
    echo -n "Testing $name... "
    
    response=$(curl -s "$url")
    
    if echo "$response" | grep -q "$expected_field"; then
        echo -e "${GREEN}✓ PASS${NC} (contains '$expected_field')"
        return 0
    else
        echo -e "${RED}✗ FAIL${NC} (missing '$expected_field')"
        echo "  Response: ${response:0:100}..."
        return 1
    fi
}

# ==================================================================
# Run Tests
# ==================================================================

PASS_COUNT=0
FAIL_COUNT=0

echo "Basic Connectivity Tests:"
echo "------------------------"

# Test 1: Health endpoint
if test_json_response "Health Check" "$BASE_URL/health" "healthy"; then
    ((PASS_COUNT++))
else
    ((FAIL_COUNT++))
fi

# Test 2: Home page
if test_endpoint "Home Page" "$BASE_URL/"; then
    ((PASS_COUNT++))
else
    ((FAIL_COUNT++))
fi

# Test 3: API events endpoint
if test_json_response "Events API" "$BASE_URL/api/events" "status"; then
    ((PASS_COUNT++))
else
    ((FAIL_COUNT++))
fi

# Test 4: Static files
if test_endpoint "Static CSS" "$BASE_URL/static/style.css"; then
    ((PASS_COUNT++))
else
    ((FAIL_COUNT++))
fi

# Test 5: 404 handling
if test_endpoint "404 Error Page" "$BASE_URL/nonexistent-page" "404"; then
    ((PASS_COUNT++))
else
    ((FAIL_COUNT++))
fi

echo ""
echo "========================================"
echo "Test Summary"
echo "========================================"
echo -e "Passed: ${GREEN}$PASS_COUNT${NC}"
echo -e "Failed: ${RED}$FAIL_COUNT${NC}"
echo ""

if [ $FAIL_COUNT -eq 0 ]; then
    echo -e "${GREEN}✓ All tests passed!${NC}"
    echo ""
    echo "Next steps:"
    echo "  1. Open $BASE_URL in your browser"
    echo "  2. Verify events are displayed correctly"
    echo "  3. Check images load properly"
    exit 0
else
    echo -e "${RED}✗ Some tests failed${NC}"
    echo ""
    echo "Troubleshooting:"
    echo "  1. Check application logs:"
    echo "     sudo journalctl -u unievent -n 50"
    echo "  2. Verify environment variables:"
    echo "     env | grep -E 'API_KEY|S3_BUCKET|ENVIRONMENT'"
    echo "  3. Test health endpoint manually:"
    echo "     curl $BASE_URL/health"
    exit 1
fi
