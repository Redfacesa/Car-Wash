#!/usr/bin/env python3
"""
WashGo Backend API Testing Suite
Tests all backend endpoints comprehensively following the complete user flow
"""

import requests
import json
from datetime import datetime, timedelta
import sys
import time

# API Configuration
BASE_URL = "https://washanywhere.preview.emergentagent.com/api"

class WashGoAPITester:
    def __init__(self):
        self.base_url = BASE_URL
        self.customer_token = None
        self.washer_token = None
        self.customer_id = None
        self.washer_id = None
        self.service_id = None
        self.booking_id = None
        self.test_results = []
        
    def log_test(self, test_name, success, message="", response_data=None):
        """Log test results"""
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        self.test_results.append({
            "test": test_name,
            "success": success,
            "message": message,
            "response_data": response_data
        })
        
    def make_request(self, method, endpoint, data=None, token=None):
        """Make HTTP request with proper headers"""
        url = f"{self.base_url}{endpoint}"
        headers = {"Content-Type": "application/json"}
        
        if token:
            headers["Authorization"] = f"Bearer {token}"
            
        try:
            if method == "GET":
                response = requests.get(url, headers=headers, timeout=30)
            elif method == "POST":
                response = requests.post(url, json=data, headers=headers, timeout=30)
            elif method == "PUT":
                response = requests.put(url, json=data, headers=headers, timeout=30)
            else:
                raise ValueError(f"Unsupported method: {method}")
                
            return response
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return None
    
    def test_customer_registration(self):
        """Test customer registration"""
        print("\n=== Testing Customer Registration ===")
        
        customer_data = {
            "email": "sarah.johnson@washgo.com",
            "password": "SecurePass123!",
            "name": "Sarah Johnson",
            "phone": "+27821234567",
            "role": "customer"
        }
        
        response = self.make_request("POST", "/auth/register", customer_data)
        
        if response and response.status_code == 200:
            data = response.json()
            if "token" in data and "user" in data:
                self.customer_token = data["token"]
                self.customer_id = data["user"]["id"]
                self.log_test("Customer Registration", True, f"Customer registered successfully. ID: {self.customer_id}")
                return True
            else:
                self.log_test("Customer Registration", False, "Missing token or user in response")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Customer Registration", False, f"Registration failed: {error_msg}")
        
        return False
    
    def test_washer_registration(self):
        """Test washer registration"""
        print("\n=== Testing Washer Registration ===")
        
        washer_data = {
            "email": "mike.wilson@washgo.com",
            "password": "SecurePass123!",
            "name": "Mike Wilson",
            "phone": "+27829876543",
            "role": "washer",
            "bio": "Professional car washer with 5 years experience"
        }
        
        response = self.make_request("POST", "/auth/register", washer_data)
        
        if response and response.status_code == 200:
            data = response.json()
            if "token" in data and "user" in data:
                self.washer_token = data["token"]
                self.washer_id = data["user"]["id"]
                self.log_test("Washer Registration", True, f"Washer registered successfully. ID: {self.washer_id}")
                return True
            else:
                self.log_test("Washer Registration", False, "Missing token or user in response")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Washer Registration", False, f"Registration failed: {error_msg}")
        
        return False
    
    def test_customer_login(self):
        """Test customer login"""
        print("\n=== Testing Customer Login ===")
        
        login_data = {
            "email": "sarah.johnson@washgo.com",
            "password": "SecurePass123!"
        }
        
        response = self.make_request("POST", "/auth/login", login_data)
        
        if response and response.status_code == 200:
            data = response.json()
            if "token" in data:
                self.log_test("Customer Login", True, "Customer login successful")
                return True
            else:
                self.log_test("Customer Login", False, "Missing token in response")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Customer Login", False, f"Login failed: {error_msg}")
        
        return False
    
    def test_washer_login(self):
        """Test washer login"""
        print("\n=== Testing Washer Login ===")
        
        login_data = {
            "email": "mike.wilson@washgo.com",
            "password": "SecurePass123!"
        }
        
        response = self.make_request("POST", "/auth/login", login_data)
        
        if response and response.status_code == 200:
            data = response.json()
            if "token" in data:
                self.log_test("Washer Login", True, "Washer login successful")
                return True
            else:
                self.log_test("Washer Login", False, "Missing token in response")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Washer Login", False, f"Login failed: {error_msg}")
        
        return False
    
    def test_get_current_user(self):
        """Test getting current user info"""
        print("\n=== Testing Get Current User ===")
        
        # Test customer
        response = self.make_request("GET", "/auth/me", token=self.customer_token)
        if response and response.status_code == 200:
            data = response.json()
            if data.get("role") == "customer":
                self.log_test("Get Customer Info", True, f"Customer info retrieved: {data['name']}")
            else:
                self.log_test("Get Customer Info", False, "Wrong role returned")
        else:
            self.log_test("Get Customer Info", False, "Failed to get customer info")
        
        # Test washer
        response = self.make_request("GET", "/auth/me", token=self.washer_token)
        if response and response.status_code == 200:
            data = response.json()
            if data.get("role") == "washer":
                self.log_test("Get Washer Info", True, f"Washer info retrieved: {data['name']}")
                return True
            else:
                self.log_test("Get Washer Info", False, "Wrong role returned")
        else:
            self.log_test("Get Washer Info", False, "Failed to get washer info")
        
        return False
    
    def test_get_services(self):
        """Test getting services (should auto-create default services)"""
        print("\n=== Testing Get Services ===")
        
        response = self.make_request("GET", "/services")
        
        if response and response.status_code == 200:
            services = response.json()
            if len(services) >= 4:  # Should have 4 default services
                self.service_id = services[0]["id"]  # Use first service for booking
                service_names = [s["name"] for s in services]
                self.log_test("Get Services", True, f"Retrieved {len(services)} services: {', '.join(service_names)}")
                return True
            else:
                self.log_test("Get Services", False, f"Expected at least 4 services, got {len(services)}")
        else:
            self.log_test("Get Services", False, "Failed to retrieve services")
        
        return False
    
    def test_create_booking(self):
        """Test creating a booking as customer"""
        print("\n=== Testing Create Booking ===")
        
        if not self.service_id:
            self.log_test("Create Booking", False, "No service ID available")
            return False
        
        # Schedule for tomorrow
        scheduled_time = (datetime.utcnow() + timedelta(days=1)).isoformat() + "Z"
        
        booking_data = {
            "service_id": self.service_id,
            "vehicle_type": "sedan",
            "vehicle_make": "Toyota",
            "vehicle_model": "Camry",
            "vehicle_color": "Silver",
            "location_address": "123 Main Street, Cape Town, South Africa",
            "location_latitude": -33.9249,
            "location_longitude": 18.4241,
            "scheduled_time": scheduled_time,
            "before_image": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAYEBQYFBAYGBQYHBwYIChAKCgkJChQODwwQFxQYGBcUFhYaHSUfGhsjHBYWICwgIyYnKSopGR8tMC0oMCUoKSj/2wBDAQcHBwoIChMKChMoGhYaKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCj/wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAv/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFQEBAQAAAAAAAAAAAAAAAAAAAAX/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIRAxEAPwCdABmX/9k="
        }
        
        response = self.make_request("POST", "/bookings", booking_data, token=self.customer_token)
        
        if response and response.status_code == 200:
            booking = response.json()
            if booking.get("id") and booking.get("status") == "pending":
                self.booking_id = booking["id"]
                self.log_test("Create Booking", True, f"Booking created successfully. ID: {self.booking_id}, Price: R{booking['price']}")
                return True
            else:
                self.log_test("Create Booking", False, "Missing booking ID or wrong status")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Create Booking", False, f"Booking creation failed: {error_msg}")
        
        return False
    
    def test_get_customer_bookings(self):
        """Test getting customer's bookings"""
        print("\n=== Testing Get Customer Bookings ===")
        
        response = self.make_request("GET", "/bookings/my-bookings", token=self.customer_token)
        
        if response and response.status_code == 200:
            bookings = response.json()
            if len(bookings) > 0:
                self.log_test("Get Customer Bookings", True, f"Retrieved {len(bookings)} bookings")
                return True
            else:
                self.log_test("Get Customer Bookings", False, "No bookings found")
        else:
            self.log_test("Get Customer Bookings", False, "Failed to retrieve customer bookings")
        
        return False
    
    def test_get_available_jobs(self):
        """Test washer getting available jobs"""
        print("\n=== Testing Get Available Jobs ===")
        
        response = self.make_request("GET", "/bookings/available", token=self.washer_token)
        
        if response and response.status_code == 200:
            jobs = response.json()
            if len(jobs) > 0:
                self.log_test("Get Available Jobs", True, f"Found {len(jobs)} available jobs")
                return True
            else:
                self.log_test("Get Available Jobs", False, "No available jobs found")
        else:
            self.log_test("Get Available Jobs", False, "Failed to retrieve available jobs")
        
        return False
    
    def test_accept_booking(self):
        """Test washer accepting a booking"""
        print("\n=== Testing Accept Booking ===")
        
        if not self.booking_id:
            self.log_test("Accept Booking", False, "No booking ID available")
            return False
        
        response = self.make_request("PUT", f"/bookings/{self.booking_id}/accept", token=self.washer_token)
        
        if response and response.status_code == 200:
            self.log_test("Accept Booking", True, "Booking accepted successfully")
            return True
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Accept Booking", False, f"Failed to accept booking: {error_msg}")
        
        return False
    
    def test_start_booking(self):
        """Test washer starting a booking"""
        print("\n=== Testing Start Booking ===")
        
        if not self.booking_id:
            self.log_test("Start Booking", False, "No booking ID available")
            return False
        
        response = self.make_request("PUT", f"/bookings/{self.booking_id}/start", token=self.washer_token)
        
        if response and response.status_code == 200:
            self.log_test("Start Booking", True, "Booking started successfully")
            return True
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Start Booking", False, f"Failed to start booking: {error_msg}")
        
        return False
    
    def test_complete_booking(self):
        """Test washer completing a booking"""
        print("\n=== Testing Complete Booking ===")
        
        if not self.booking_id:
            self.log_test("Complete Booking", False, "No booking ID available")
            return False
        
        completion_data = {
            "after_image": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAYEBQYFBAYGBQYHBwYIChAKCgkJChQODwwQFxQYGBcUFhYaHSUfGhsjHBYWICwgIyYnKSopGR8tMC0oMCUoKSj/2wBDAQcHBwoIChMKChMoGhYaKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCj/wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAv/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFQEBAQAAAAAAAAAAAAAAAAAAAAX/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIRAxEAPwCdABmX/9k="
        }
        
        response = self.make_request("PUT", f"/bookings/{self.booking_id}/complete", completion_data, token=self.washer_token)
        
        if response and response.status_code == 200:
            self.log_test("Complete Booking", True, "Booking completed successfully")
            return True
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Complete Booking", False, f"Failed to complete booking: {error_msg}")
        
        return False
    
    def test_get_earnings(self):
        """Test getting washer earnings"""
        print("\n=== Testing Get Earnings ===")
        
        response = self.make_request("GET", "/earnings", token=self.washer_token)
        
        if response and response.status_code == 200:
            earnings = response.json()
            if "total_earnings" in earnings and "total_jobs" in earnings:
                self.log_test("Get Earnings", True, f"Total earnings: R{earnings['total_earnings']}, Jobs: {earnings['total_jobs']}")
                return True
            else:
                self.log_test("Get Earnings", False, "Missing earnings data")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Get Earnings", False, f"Failed to get earnings: {error_msg}")
        
        return False
    
    def test_create_review(self):
        """Test customer creating a review"""
        print("\n=== Testing Create Review ===")
        
        if not self.booking_id:
            self.log_test("Create Review", False, "No booking ID available")
            return False
        
        review_data = {
            "booking_id": self.booking_id,
            "rating": 5,
            "comment": "Excellent service! My car looks brand new. Mike was professional and thorough."
        }
        
        response = self.make_request("POST", "/reviews", review_data, token=self.customer_token)
        
        if response and response.status_code == 200:
            review = response.json()
            if review.get("rating") == 5:
                self.log_test("Create Review", True, f"Review created successfully. Rating: {review['rating']}/5")
                return True
            else:
                self.log_test("Create Review", False, "Review data mismatch")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Create Review", False, f"Failed to create review: {error_msg}")
        
        return False
    
    def test_get_washer_reviews(self):
        """Test getting washer reviews"""
        print("\n=== Testing Get Washer Reviews ===")
        
        if not self.washer_id:
            self.log_test("Get Washer Reviews", False, "No washer ID available")
            return False
        
        response = self.make_request("GET", f"/reviews/washer/{self.washer_id}")
        
        if response and response.status_code == 200:
            reviews = response.json()
            if len(reviews) > 0:
                avg_rating = sum(r["rating"] for r in reviews) / len(reviews)
                self.log_test("Get Washer Reviews", True, f"Retrieved {len(reviews)} reviews. Average rating: {avg_rating:.1f}/5")
                return True
            else:
                self.log_test("Get Washer Reviews", False, "No reviews found")
        else:
            self.log_test("Get Washer Reviews", False, "Failed to retrieve washer reviews")
        
        return False
    
    def test_cancel_booking_flow(self):
        """Test customer canceling a booking"""
        print("\n=== Testing Cancel Booking Flow ===")
        
        # Create a new booking to cancel
        if not self.service_id:
            self.log_test("Cancel Booking Setup", False, "No service ID available")
            return False
        
        scheduled_time = (datetime.utcnow() + timedelta(days=2)).isoformat() + "Z"
        
        booking_data = {
            "service_id": self.service_id,
            "vehicle_type": "hatchback",
            "vehicle_make": "Volkswagen",
            "vehicle_model": "Polo",
            "vehicle_color": "Red",
            "location_address": "456 Oak Avenue, Johannesburg, South Africa",
            "location_latitude": -26.2041,
            "location_longitude": 28.0473,
            "scheduled_time": scheduled_time
        }
        
        response = self.make_request("POST", "/bookings", booking_data, token=self.customer_token)
        
        if response and response.status_code == 200:
            cancel_booking_id = response.json()["id"]
            
            # Now cancel it
            response = self.make_request("PUT", f"/bookings/{cancel_booking_id}/cancel", token=self.customer_token)
            
            if response and response.status_code == 200:
                self.log_test("Cancel Booking", True, "Booking cancelled successfully")
                return True
            else:
                error_msg = response.json().get("detail", "Unknown error") if response else "No response"
                self.log_test("Cancel Booking", False, f"Failed to cancel booking: {error_msg}")
        else:
            self.log_test("Cancel Booking Setup", False, "Failed to create booking for cancellation test")
        
        return False
    
    def run_all_tests(self):
        """Run all tests in sequence"""
        print("🚀 Starting WashGo Backend API Tests")
        print(f"🌐 Testing API at: {self.base_url}")
        print("=" * 60)
        
        # Authentication Tests
        auth_success = (
            self.test_customer_registration() and
            self.test_washer_registration() and
            self.test_customer_login() and
            self.test_washer_login() and
            self.test_get_current_user()
        )
        
        if not auth_success:
            print("\n❌ Authentication tests failed. Stopping execution.")
            return False
        
        # Services Test
        if not self.test_get_services():
            print("\n❌ Services test failed. Stopping execution.")
            return False
        
        # Complete Booking Flow
        booking_flow_success = (
            self.test_create_booking() and
            self.test_get_customer_bookings() and
            self.test_get_available_jobs() and
            self.test_accept_booking() and
            self.test_start_booking() and
            self.test_complete_booking()
        )
        
        if not booking_flow_success:
            print("\n❌ Booking flow tests failed.")
            return False
        
        # Earnings and Reviews
        self.test_get_earnings()
        self.test_create_review()
        self.test_get_washer_reviews()
        
        # Additional Tests
        self.test_cancel_booking_flow()
        
        return True
    
    def print_summary(self):
        """Print test summary"""
        print("\n" + "=" * 60)
        print("📊 TEST SUMMARY")
        print("=" * 60)
        
        passed = sum(1 for result in self.test_results if result["success"])
        total = len(self.test_results)
        
        print(f"Total Tests: {total}")
        print(f"Passed: {passed}")
        print(f"Failed: {total - passed}")
        print(f"Success Rate: {(passed/total)*100:.1f}%")
        
        if total - passed > 0:
            print("\n❌ FAILED TESTS:")
            for result in self.test_results:
                if not result["success"]:
                    print(f"  • {result['test']}: {result['message']}")
        
        print("\n" + "=" * 60)
        return passed == total

def main():
    """Main test execution"""
    tester = WashGoAPITester()
    
    try:
        success = tester.run_all_tests()
        tester.print_summary()
        
        if success:
            print("🎉 All tests passed! WashGo backend is working correctly.")
            sys.exit(0)
        else:
            print("💥 Some tests failed. Check the summary above.")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n💥 Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()