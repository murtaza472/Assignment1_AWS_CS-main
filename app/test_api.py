#!/usr/bin/env python3
"""Quick test script to verify Ticketmaster API credentials work"""
import os
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

api_key = os.getenv('API_KEY')
api_endpoint = os.getenv('API_ENDPOINT', 'https://app.ticketmaster.com/discovery/v2/events.json')

print("=" * 60)
print("Testing Ticketmaster API Credentials")
print("=" * 60)
print(f"API Key: {api_key[:10]}...{api_key[-4:]} (masked)")
print(f"Endpoint: {api_endpoint}")
print()

# Test API call
try:
    print("Making test API call...")
    response = requests.get(
        api_endpoint,
        params={
            'apikey': api_key,
            'size': 5,
            'sort': 'date,asc'
        },
        timeout=10
    )
    
    print(f"Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        events = data.get('_embedded', {}).get('events', [])
        
        print(f"\n✅ SUCCESS! Fetched {len(events)} events")
        print("\nSample Events:")
        for i, event in enumerate(events[:3], 1):
            print(f"  {i}. {event.get('name', 'Unknown')}")
            print(f"     Date: {event.get('dates', {}).get('start', {}).get('localDate', 'Unknown')}")
        
        print("\n✅ Your API credentials are working perfectly!")
        
    elif response.status_code == 401:
        print("\n❌ ERROR: Invalid API key (401 Unauthorized)")
        print("Please check your API_KEY in .env file")
        
    elif response.status_code == 429:
        print("\n⚠️  WARNING: Rate limit exceeded (429)")
        print("Wait a moment and try again")
        
    else:
        print(f"\n⚠️  Unexpected status code: {response.status_code}")
        print(f"Response: {response.text[:200]}")
        
except requests.exceptions.Timeout:
    print("\n❌ ERROR: Request timed out")
    print("Check your internet connection")
    
except Exception as e:
    print(f"\n❌ ERROR: {e}")

print("\n" + "=" * 60)
