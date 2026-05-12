# Public Event API Evaluation

## Document Purpose

This document evaluates candidate public APIs for fetching event data for the UniEvent system. The selected API must provide reliable, free or low-cost access to event information with image support, suitable for a university AWS deployment project.

**Evaluation Date:** March 2026  
**Evaluator:** Cloud Architect  
**Project:** UniEvent - University Event Management System

---

## Evaluation Criteria

| Criterion | Weight | Description |
|-----------|--------|-------------|
| **Cost** | High | Free tier or reasonable limits for educational use |
| **Reliability** | High | Uptime, rate limits, SLA |
| **Data Quality** | High | Rich event metadata, images, descriptions |
| **Documentation** | Medium | Clear API docs, examples |
| **Authentication** | Medium | Simple auth mechanism (API key preferred) |
| **Rate Limits** | Medium | Sufficient for periodic fetching (e.g., hourly) |
| **Image Support** | High | Event posters/images available |
| **Data Format** | Low | JSON preferred |
| **Event Relevance** | Medium | Suitable for university audience |

---

## Candidate API #1: Ticketmaster Discovery API

### Overview
- **Provider:** Ticketmaster (Live Nation Entertainment)
- **Website:** https://developer.ticketmaster.com/
- **Documentation:** https://developer.ticketmaster.com/products-and-docs/apis/discovery-api/v2/
- **Type:** Concerts, Sports, Arts, Theatre, Family Events

### Key Features
- Comprehensive event database (concerts, sports, theatre, etc.)
- High-quality event images in multiple sizes
- Venue information with geolocation
- Classification system (genres, segments)
- Attraction/performer details

### Authentication
- **Method:** API Key (passed as `apikey` query parameter)
- **Registration:** Required (free developer account)
- **Setup Complexity:** Low (instant API key on registration)

### Rate Limits
- **Free Tier:** 5,000 API calls per day (rate limit: 5 requests/second)
- **Deep Paging:** Limited to 1,000 results per search
- **Sufficient for UniEvent:** ✅ Yes (hourly fetch = 24 calls/day)

### Data Quality
- **Event Fields Available:**
  - ✅ Event name (`name`)
  - ✅ Date/time (`dates.start.localDate`, `dates.start.localTime`)
  - ✅ Venue name and address (`_embedded.venues[0]`)
  - ✅ Description (`info`, `pleaseNote`)
  - ✅ Category/Genre (`classifications`)
  - ✅ Image URLs (`images[]` - multiple sizes)
  - ✅ Ticket URL (`url`)
  - ✅ Price range (`priceRanges`)

- **Sample Response:**
```json
{
  "_embedded": {
    "events": [
      {
        "name": "Taylor Swift | The Eras Tour",
        "type": "event",
        "id": "vvG1HZ4pnCkRZf",
        "url": "https://www.ticketmaster.com/event/vvG1HZ4pnCkRZf",
        "dates": {
          "start": {
            "localDate": "2024-03-15",
            "localTime": "19:00:00"
          },
          "status": { "code": "onsale" }
        },
        "info": "The most anticipated tour of 2024...",
        "images": [
          {
            "ratio": "16_9",
            "url": "https://s1.ticketm.net/dam/a/abc/image_16_9.jpg",
            "width": 1024,
            "height": 576
          }
        ],
        "_embedded": {
          "venues": [{
            "name": "Madison Square Garden",
            "city": { "name": "New York" },
            "state": { "name": "New York" },
            "address": { "line1": "4 Pennsylvania Plaza" }
          }]
        },
        "classifications": [{
          "segment": { "name": "Music" },
          "genre": { "name": "Pop" }
        }]
      }
    ]
  },
  "page": { "size": 20, "totalElements": 1523, "totalPages": 77, "number": 0 }
}
```

### Image Availability
- **Format:** Direct URL (HTTPS)
- **Sizes:** Multiple (16:9, 4:3, 3:2 ratios; various resolutions)
- **Quality:** High (up to 2048px wide)
- **Download Allowed:** ✅ Yes (for display purposes)

### Pros
- ✅ Excellent documentation with interactive explorer
- ✅ High-quality images in multiple sizes
- ✅ Rich event metadata (venue, pricing, classifications)
- ✅ Simple API key authentication
- ✅ Generous free tier (5,000 calls/day)
- ✅ Well-structured JSON responses
- ✅ Global event coverage

### Cons
- ❌ Primarily entertainment events (concerts, sports)
- ❌ May not have academic/campus-specific events
- ❌ Response structure is deeply nested
- ❌ Some events lack descriptions

### Overall Score
| Criterion | Score (1-5) | Notes |
|-----------|-------------|-------|
| Cost | 5 | Generous free tier |
| Reliability | 5 | Enterprise-grade API |
| Data Quality | 5 | Rich metadata, descriptions |
| Documentation | 5 | Excellent with API explorer |
| Authentication | 5 | Simple API key |
| Rate Limits | 4 | 5000/day sufficient |
| Image Support | 5 | Multiple sizes, high quality |
| **Total** | **34/35** | **Highly recommended** |

---

## Candidate API #2: Eventbrite API

### Overview
- **Provider:** Eventbrite
- **Website:** https://www.eventbrite.com/platform/api
- **Documentation:** https://www.eventbrite.com/platform/api#/introduction
- **Type:** All event types including educational, workshops, conferences

### Key Features
- Wide variety of events (educational, professional, social)
- Event organizer information
- Ticket availability
- Category filtering
- Location-based search

### Authentication
- **Method:** OAuth 2.0 Bearer Token
- **Registration:** Required (developer account + app creation)
- **Setup Complexity:** Medium (requires OAuth flow setup)

### Rate Limits
- **Free Tier:** 1,000 calls per hour (was recently reduced)
- **Authenticated:** Varies by endpoint
- **Sufficient for UniEvent:** ⚠️ Marginal (may hit limits with image downloads)

### Data Quality
- **Event Fields Available:**
  - ✅ Event name (`name.text`)
  - ✅ Date/time (`start.local`, `end.local`)
  - ✅ Venue (requires separate API call)
  - ✅ Description (`description.text`, `description.html`)
  - ✅ Category (`category_id`)
  - ✅ Logo/Image (`logo.url`)
  - ⚠️ Full venue details require expansion

- **Sample Response:**
```json
{
  "events": [
    {
      "id": "123456789",
      "name": { "text": "Python Workshop for Beginners" },
      "description": { "text": "Learn Python basics..." },
      "start": { "local": "2024-03-20T14:00:00" },
      "end": { "local": "2024-03-20T17:00:00" },
      "logo": {
        "url": "https://img.evbuc.com/image.jpg",
        "original": { "url": "https://img.evbuc.com/original.jpg" }
      },
      "venue_id": "98765",
      "category_id": "102",
      "is_free": true
    }
  ],
  "pagination": { "page_number": 1, "page_count": 10 }
}
```

### Image Availability
- **Format:** Direct URL
- **Sizes:** Original + cropped versions
- **Quality:** Medium-High
- **Download Allowed:** ✅ Yes

### Pros
- ✅ More diverse event types (educational, workshops)
- ✅ Better for university-relevant content
- ✅ Rich description fields (HTML supported)
- ✅ Free event filtering available

### Cons
- ❌ OAuth 2.0 more complex than API key
- ❌ Rate limits recently reduced
- ❌ Venue details require separate API call
- ❌ Some endpoints deprecated
- ❌ Documentation less comprehensive than Ticketmaster

### Overall Score
| Criterion | Score (1-5) | Notes |
|-----------|-------------|-------|
| Cost | 4 | Free but limited |
| Reliability | 4 | Generally stable |
| Data Quality | 4 | Good but requires expansions |
| Documentation | 3 | Adequate but dated |
| Authentication | 3 | OAuth adds complexity |
| Rate Limits | 3 | 1000/hour may be limiting |
| Image Support | 4 | Good quality images |
| **Total** | **25/35** | **Acceptable alternative** |

---

## Candidate API #3: PredictHQ Events API

### Overview
- **Provider:** PredictHQ
- **Website:** https://www.predicthq.com/
- **Documentation:** https://docs.predicthq.com/
- **Type:** Aggregated events (concerts, conferences, sports, academic)

### Key Features
- Event intelligence platform
- Demand forecasting data
- Multiple event categories
- Geolocation filtering
- Impact scoring

### Authentication
- **Method:** Bearer Token (API key)
- **Registration:** Required (free trial available)
- **Setup Complexity:** Low

### Rate Limits
- **Free Trial:** 14 days, then paid plans required
- **Paid Plans:** Start at $500/month
- **Sufficient for UniEvent:** ❌ No (not suitable for student project)

### Data Quality
- **Event Fields Available:**
  - ✅ Title (`title`)
  - ✅ Date (`start`, `end`)
  - ⚠️ Location (coordinates, not always address)
  - ⚠️ Description (limited)
  - ✅ Category
  - ❌ Images (not provided in free tier)

- **Sample Response:**
```json
{
  "results": [
    {
      "id": "abc123",
      "title": "University Tech Conference",
      "category": "conferences",
      "start": "2024-03-25T09:00:00Z",
      "end": "2024-03-25T18:00:00Z",
      "location": [40.7128, -74.0060],
      "country": "US",
      "rank": 75
    }
  ]
}
```

### Image Availability
- **Format:** Not provided in API
- **Quality:** N/A
- **Download Allowed:** N/A

### Pros
- ✅ Academic/conference events included
- ✅ Simple bearer token auth
- ✅ Event impact/demand data

### Cons
- ❌ **No free tier** (only 14-day trial)
- ❌ Expensive paid plans ($500+/month)
- ❌ No event images in API
- ❌ Limited descriptions
- ❌ Not suitable for student/educational projects

### Overall Score
| Criterion | Score (1-5) | Notes |
|-----------|-------------|-------|
| Cost | 1 | No free tier - disqualifying |
| Reliability | 4 | Enterprise service |
| Data Quality | 3 | Missing images |
| Documentation | 4 | Good docs |
| Authentication | 4 | Simple bearer token |
| Rate Limits | 2 | Trial only |
| Image Support | 1 | No images |
| **Total** | **19/35** | **Not recommended** |

---

## Comparison Summary

| Feature | Ticketmaster | Eventbrite | PredictHQ |
|---------|--------------|------------|-----------|
| **Free Tier** | ✅ 5,000/day | ⚠️ 1,000/hour | ❌ Trial only |
| **Rate Limit** | 5 req/sec | 1,000/hour | N/A |
| **Auth Method** | API Key | OAuth 2.0 | Bearer Token |
| **Image Quality** | ✅ Excellent | ✅ Good | ❌ None |
| **Event Types** | Entertainment | All types | All types |
| **Documentation** | ✅ Excellent | ⚠️ Adequate | ✅ Good |
| **Overall Score** | **34/35** | **25/35** | **19/35** |
| **Recommendation** | ✅ **Selected** | Alternative | ❌ Rejected |

---

## Final Recommendation

### Selected API: **Ticketmaster Discovery API**

### Justification

1. **Best Free Tier:** 5,000 API calls per day is extremely generous for a student project. With hourly fetching (24 calls/day), we have >200x headroom.

2. **Simplest Authentication:** API key passed as query parameter is the simplest possible auth mechanism—no OAuth flows, no token refresh logic.

3. **Excellent Image Support:** Multiple image sizes with direct URLs, allowing us to:
   - Choose appropriate resolution for display
   - Store images efficiently in S3
   - Generate thumbnails if needed

4. **Rich Event Data:** Provides all required fields:
   - Event title, date, time
   - Venue name and address
   - Description/info
   - Multiple high-quality images
   - Category/genre classification

5. **Enterprise Reliability:** Ticketmaster is a major platform with high uptime SLA.

6. **Easy to Explain in Viva:** Clear API structure, well-documented, and widely known platform makes it easy to discuss and demonstrate.

### Why Not Eventbrite?
- OAuth 2.0 adds unnecessary complexity for a student project
- Rate limits are more restrictive
- Would require additional API calls to get venue details
- Documentation is less comprehensive

### Why Not PredictHQ?
- **Disqualifying Factor:** No free tier beyond 14-day trial
- No images provided in the API
- Cost prohibitive for educational use ($500+/month)

---

## Implementation Considerations

### API Key Storage
```
AWS Systems Manager Parameter Store:
├── /unievent/api-key          (SecureString) - Ticketmaster API key
├── /unievent/api-endpoint     (String) - https://app.ticketmaster.com/discovery/v2/events
└── /unievent/s3-bucket        (String) - Bucket name for images
```

### Fetch Frequency
- **Recommended:** Every 1 hour (24 calls/day)
- **Rationale:** Events don't change frequently; hourly is sufficient
- **Rate Limit Impact:** <1% of daily quota

### Error Handling Strategy
1. **401 Unauthorized:** Invalid API key → log error, use cached data
2. **429 Too Many Requests:** Rate limited → exponential backoff
3. **Timeout:** Network issue → retry once, then use cache
4. **Empty Response:** No events found → display "No upcoming events"
5. **Malformed JSON:** API issue → log error, use cache

### Rate Limit Management
```python
# Conservative approach:
REQUESTS_PER_FETCH = 1      # Single request per fetch cycle
FETCH_INTERVAL = 3600       # 1 hour between fetches
DAILY_REQUESTS = 24         # Well under 5,000 limit
SAFETY_MARGIN = 99.5%       # 4,976 requests unused daily
```

---

## API Endpoints Used

### Primary Endpoint: Search Events
```
GET https://app.ticketmaster.com/discovery/v2/events.json
```

### Query Parameters
| Parameter | Value | Purpose |
|-----------|-------|---------|
| `apikey` | {API_KEY} | Authentication |
| `size` | 50 | Events per request |
| `classificationName` | music,arts,sports | Event types |
| `city` | {city_name} | Location filter |
| `startDateTime` | {ISO_datetime} | Future events only |
| `sort` | date,asc | Chronological order |

### Example Request
```bash
curl "https://app.ticketmaster.com/discovery/v2/events.json?apikey=YOUR_API_KEY&size=20&city=New+York&classificationName=music"
```

---

## Testing Notes

### Test API Key
Register at https://developer.ticketmaster.com/ to get a free API key instantly.

### Sample Test Command
```bash
# Test the API (replace YOUR_API_KEY)
curl -s "https://app.ticketmaster.com/discovery/v2/events.json?apikey=YOUR_API_KEY&size=5&city=Boston" | jq '.page'
```

### Expected Response Structure
```json
{
  "_embedded": { "events": [...] },
  "_links": { "self": {...}, "next": {...} },
  "page": { "size": 5, "totalElements": 1234, "totalPages": 247, "number": 0 }
}
```

---

## Backup Plan

If Ticketmaster API becomes unavailable:

1. **Primary Fallback:** Return cached data from last successful fetch
2. **Secondary Fallback:** Load sample events from local JSON file
3. **Graceful Degradation:** Display "Events temporarily unavailable" message
4. **Alternative API:** Switch to Eventbrite (would require code changes for OAuth)

---

## Deployment Checklist

- [ ] Register for Ticketmaster Developer account
- [ ] Obtain API key from developer portal
- [ ] Store API key in AWS SSM Parameter Store as SecureString
- [ ] Configure `/unievent/api-endpoint` parameter
- [ ] Test API connectivity from EC2 instance
- [ ] Verify NAT Gateway allows outbound HTTPS (port 443)
- [ ] Set up cron job for periodic fetching
- [ ] Monitor CloudWatch for API errors

---

## References

1. Ticketmaster Discovery API Documentation: https://developer.ticketmaster.com/products-and-docs/apis/discovery-api/v2/
2. Eventbrite API Documentation: https://www.eventbrite.com/platform/api
3. PredictHQ Documentation: https://docs.predicthq.com/
