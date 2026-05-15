# Requirements Document

## Introduction

A web-based nail salon booking platform built with Next.js (frontend) and Python/FastAPI (backend). The system enables clients to book appointments with preferred nail technicians, supports repeat client experiences through preference and history tracking, and provides salon staff with simple daily operation tools including schedule management and walk-in handling.

The platform serves three primary user roles: clients who book services, nail technicians who manage their schedules and client interactions, and salon managers/admins who oversee operations and configuration.

## Glossary

- **Booking_System**: The overall nail salon booking web application
- **Client**: A registered or walk-in customer who books nail services
- **Technician**: A nail salon staff member who performs nail services
- **Manager**: A salon owner or administrator with full system access
- **Preferred_Technician**: A technician that a client has designated as their favorite in their profile
- **Walk_In**: A client who arrives at the salon without a prior appointment
- **Appointment**: A confirmed booking for a specific service, technician, time slot, and client
- **Service_Catalog**: The collection of available nail services with pricing and duration
- **Availability_Schedule**: The time blocks during which a technician is available to accept bookings
- **Slot**: A specific date and time window available for booking
- **No_Show**: A client who fails to appear for a confirmed appointment
- **Cancellation_Window**: The time period before an appointment during which cancellation is free of charge
- **Auth_Service**: The authentication and authorization component
- **Notification_Service**: The component responsible for sending email notifications
- **Booking_Service**: The backend component that manages appointment creation and conflict resolution
- **Schedule_Service**: The backend component that manages technician availability and daily schedules
- **Client_Profile**: A stored record of a client's personal details, preferences, and booking history

---

## Requirements

### Requirement 1: Client Account Management

**User Story:** As a client, I want to create and manage my account, so that I can save my preferences and access my booking history across sessions.

#### Acceptance Criteria

1. WHEN a client submits a registration form, THE Auth_Service SHALL accept an email address (conforming to RFC 5322 format) and a password of at least 8 characters.
2. WHEN a client initiates sign-in via Google, THE Auth_Service SHALL authenticate the client using Google OAuth 2.0.
3. WHEN a client submits a registration form with a valid email and password of at least 8 characters, THE Auth_Service SHALL check for an existing account with that email; IF no existing account is found, THEN THE Auth_Service SHALL create a new Client_Profile and send a verification email within 60 seconds.
4. IF a client attempts to register with an email address already associated with an existing account, THEN THE Auth_Service SHALL return an error message indicating the email is already in use.
5. WHEN a client requests a password reset, THE Auth_Service SHALL send a password reset link to the registered email address within 60 seconds; the link SHALL expire after 24 hours.
6. WHEN a client updates their profile, THE Booking_System SHALL allow clients to update their name (up to 100 characters), phone number (up to 20 characters), and email notification preferences (opt-in or opt-out of email reminders) in their Client_Profile.
7. WHEN a client deletes their account, THE Booking_System SHALL remove or anonymize all personally identifiable information from the Client_Profile within 30 days in compliance with GDPR.
8. IF Google OAuth authentication fails due to a provider error or user denial, THEN THE Auth_Service SHALL display an error message and allow the client to retry or use email/password registration instead.
9. WHEN a client account remains unverified for 72 hours after registration, THE Auth_Service SHALL deactivate the account and notify the client via email that they must re-register.

---

### Requirement 2: Preferred Technician Selection

**User Story:** As a repeat client, I want to designate one or more nail technicians as my favorites, so that I can quickly book with the same person each visit.

#### Acceptance Criteria

1. THE Booking_System SHALL allow a registered client to mark up to 5 technicians as Preferred_Technicians in their Client_Profile; IF a client attempts to add a sixth technician, THEN THE Booking_System SHALL reject the action and display a message indicating the 5-technician limit has been reached.
2. WHEN a client initiates the booking flow, THE Booking_System SHALL display a "Preferred Technicians" section at the top of the technician selection list; IF the client has no Preferred_Technicians, THEN THE Booking_System SHALL display the section as empty and show all available technicians below it.
3. WHEN a client selects a Preferred_Technician and that technician has no available slots on the chosen date, THE Booking_System SHALL search up to 90 calendar days ahead and display the next 3 available dates on which that technician has at least one open slot; IF no available dates exist within 90 days, THEN THE Booking_System SHALL display a message indicating no availability within the search window.
4. WHEN a client selects "Any Technician" during booking, THE Booking_System SHALL assign the first available technician based on earliest open slot; IF two technicians share the same earliest open slot, THEN THE Booking_System SHALL select the technician whose name comes first alphabetically.
5. THE Booking_System SHALL allow a client to remove a technician from their Preferred_Technicians list at any time.
6. WHEN a client completes a booking with a technician not yet in their Preferred_Technicians list and the client's list contains fewer than 5 entries, THE Booking_System SHALL prompt the client to add that technician as a Preferred_Technician; IF the client's list already contains 5 entries, THEN THE Booking_System SHALL NOT display the prompt.

---

### Requirement 3: Appointment Booking Flow

**User Story:** As a client, I want to book a nail service in a simple step-by-step flow, so that I can secure an appointment without confusion.

#### Acceptance Criteria

1. THE Booking_System SHALL present the booking flow in the following order: service selection, date and time selection, technician selection, and confirmation.
2. WHEN a client selects a service and date, THE Booking_System SHALL display only time slots where the technician has no existing booking occupying the full service duration AND the slot falls within configured business hours, returning results within 2 seconds.
3. WHEN two clients attempt to book the same technician slot simultaneously, THE Booking_Service SHALL ensure only one booking is persisted and the other client receives an error indicating the slot is no longer available, without affecting the confirmed booking.
4. WHEN a booking is confirmed, THE Booking_Service SHALL persist the Appointment record and trigger the Notification_Service to send a confirmation email to the client within 60 seconds.
5. WHEN a booking is confirmed, THE Booking_Service SHALL notify the assigned Technician via their dashboard within 10 seconds.
6. IF the Notification_Service fails to deliver a confirmation after a booking is confirmed, THEN THE Booking_Service SHALL retain the Appointment record unchanged and mark the notification as pending for retry.
7. WHEN a client reaches the confirmation step of the booking flow, THE Booking_System SHALL allow the client to add a note of up to 500 characters to the Appointment.
8. IF a client attempts to book an appointment outside of the salon's configured business hours, THEN THE Booking_System SHALL display an error message and prevent the booking from being created.
9. IF the salon's business hours have not been configured, THEN THE Booking_System SHALL block all new bookings and display an informative error message instructing staff to configure business hours.

---

### Requirement 4: Repeat Client Experience

**User Story:** As a repeat client, I want the system to remember my service history and preferences, so that I can quickly re-book past services and feel recognized.

#### Acceptance Criteria

1. THE Booking_System SHALL store the complete history of a client's past Appointments, including service name, technician name, date, and any notes.
2. WHEN a registered client views their booking history, THE Booking_System SHALL display all past Appointments sorted by date in descending order.
3. THE Booking_System SHALL allow a client to re-book a past Appointment with a single action, pre-filling the service and preferred technician from the original booking.
4. WHEN a Technician views an incoming client's profile during check-in, THE Booking_System SHALL display the client's last 5 Appointments and any saved service notes.
5. THE Booking_System SHALL allow a Technician to add or update service notes on a client's profile that persist across future Appointments.

---

### Requirement 5: Walk-In Management

**User Story:** As a salon staff member, I want to quickly register walk-in clients and assign them to an available technician, so that we can serve them without disrupting the existing schedule.

#### Acceptance Criteria

1. THE Booking_System SHALL allow a staff member to create a Walk_In Appointment using only a client name and optional phone number.
2. WHEN a Walk_In Appointment is created, THE Schedule_Service SHALL identify the technician with the earliest available slot within the current business day and assign the Walk_In to that technician; IF two technicians share the same earliest available slot, THEN THE Schedule_Service SHALL ask the techinian select one of the available techinicians including herself or himsefl and assign the selected technician to the Walk_In.
3. WHEN a Walk_In Appointment is assigned to a Technician, THE Booking_System SHALL display a real-time notification on that Technician's dashboard within 5 seconds.
4. WHEN a staff member overrides the auto-assigned Technician for a Walk_In Appointment, THE Booking_System SHALL update the assignment and notify the newly assigned Technician within 5 seconds.
5. WHEN all Technicians have no available slots within the current business day, THE Booking_System SHALL display an estimated wait time in minutes based on the current schedule and allow the Walk_In to be added to a waiting list.
6. THE Booking_System SHALL display all Walk_In Appointments with a status of "waiting," "in-progress," or "checked-in" in a dedicated section of the staff dashboard, separate from pre-booked Appointments.
7. WHEN a Walk_In client is removed from the waiting list, THE Booking_System SHALL update the waiting list display and recalculate estimated wait times for remaining entries within 5 seconds.

---

### Requirement 6: Technician Schedule Management

**User Story:** As a nail technician, I want to view and manage my daily schedule, so that I can stay organized and provide good service to each client.

#### Acceptance Criteria

1. WHEN a Technician views their schedule, THE Booking_System SHALL display a timeline view for the current day showing all confirmed Appointments, Walk_In Appointments, and blocked time slots.
2. WHEN a Technician marks a time block as unavailable, THE Schedule_Service SHALL prevent new bookings from being created in that time block; IF any existing confirmed Appointments fall within the blocked time, THEN THE Schedule_Service SHALL cancel those Appointments and notify the affected clients via email within 60 seconds.
3. WHEN a client arrives for a confirmed Appointment, THE Booking_System SHALL allow the Technician to mark that Appointment as "checked in," provided the Appointment status is "confirmed."
4. WHEN a service is finished, THE Booking_System SHALL allow the Technician to mark the Appointment as "completed," provided the Appointment status is "checked in."
5. WHEN a Technician marks an Appointment as "completed," THE Booking_System SHALL trigger the Notification_Service to send a post-service review request email to the client within 10 minutes.
6. WHEN a Technician views their schedule, THE Booking_System SHALL allow the Technician to access the Client_Profile and service notes for each upcoming Appointment.
7. WHILE a Technician is marked as unavailable, THE Booking_System SHALL display their status as unavailable to clients attempting to book.

---

### Requirement 7: Appointment Cancellation and Rescheduling

**User Story:** As a client, I want to cancel or reschedule my appointment, so that I can manage changes to my plans without penalty when given sufficient notice.

#### Acceptance Criteria

1. WHEN a client requests to cancel an Appointment at least 24 hours before the scheduled start time, THE Booking_System SHALL process the cancellation at no charge.
2. IF a client attempts to cancel an Appointment less than 24 hours before the scheduled start time, THEN THE Booking_System SHALL display the cancellation policy and require explicit confirmation before proceeding.
3. WHEN a client confirms a late cancellation, THE Booking_System SHALL process the cancellation and apply any applicable fee per the configured cancellation policy.
4. WHEN an Appointment is cancelled, THE Booking_Service SHALL update the Appointment status to "cancelled" within 30 seconds.
5. WHEN an Appointment status is updated to "cancelled," THE Booking_Service SHALL release the time slot for new bookings within 30 seconds.
6. WHEN an Appointment is cancelled, THE Notification_Service SHALL send a cancellation confirmation email to the client and notify the assigned Technician within 60 seconds.
7. WHEN a client reschedules an Appointment, THE Booking_System SHALL display only available slots for the same technician; IF no slots are available for that technician, THEN THE Booking_System SHALL display an error and allow the client to select a different technician or date.
8. WHEN an Appointment is rescheduled, THE Notification_Service SHALL send an updated confirmation email including the new date, time, and Technician name to the client and the assigned Technician within 60 seconds.
9. WHEN a Manager cancels an Appointment on behalf of a client or technician, THE Booking_System SHALL require a reason field of 1 to 500 characters and then process the cancellation using the same notification and status update flow as a client cancellation.

---

### Requirement 8: Automated Reminders and Notifications

**User Story:** As a client, I want to receive email reminders before my appointment, so that I don't forget to show up.

#### Acceptance Criteria

1. WHEN the system clock reaches 24 hours before a confirmed Appointment's scheduled start time, THE Notification_Service SHALL send an email reminder to the client.
2. WHEN the system clock reaches 2 hours before a confirmed Appointment's scheduled start time, THE Notification_Service SHALL send an email reminder to the client.
3. THE Booking_System SHALL allow a client to opt out of email reminders in their Client_Profile.
4. WHERE a client has opted out of email reminders, THE Notification_Service SHALL NOT send reminder emails for that client's Appointments.
5. WHEN an Appointment is cancelled or rescheduled, THE Notification_Service SHALL suppress any pending reminders for that Appointment.
6. IF a reminder cannot be delivered due to an invalid email address, THEN THE Notification_Service SHALL retry delivery once, and if the retry fails, SHALL log the failure and add the Client_Profile to a staff review queue.

---

### Requirement 9: Manager and Admin Operations

**User Story:** As a salon manager, I want to manage technicians, services, and view operational reports, so that I can run the salon efficiently.

#### Acceptance Criteria

1. WHEN a Manager submits a create, update, or deactivate action for a Technician account, THE Booking_System SHALL process the request and reflect the change in the system.
2. WHEN a Manager submits a create, update, or deactivate action for a service in the Service_Catalog, THE Booking_System SHALL process the request; service price SHALL be between 0.01 and 9999.99, and duration SHALL be between 1 and 480 minutes.
3. WHEN a Manager initiates deactivation of a Technician, THE Booking_System SHALL display a list of all future Appointments assigned to that Technician and require the Manager to reassign or cancel each one before deactivation completes.
4. IF a Manager attempts to complete deactivation of a Technician while unresolved future Appointments remain, THEN THE Booking_System SHALL block the deactivation and display the count of unresolved Appointments.
5. WHEN a Manager views the daily operations dashboard, THE Booking_System SHALL display total appointments, walk-ins, cancellations, and technician utilization (calculated as the percentage of scheduled appointment minutes divided by total available working minutes) for the current day.
6. WHEN a Manager requests a revenue report, THE Booking_System SHALL display results filtered by date range, technician, or service, and allow export as a CSV file.
7. THE Booking_System SHALL allow a Manager to configure the salon's business hours, cancellation policy window (between 0 and 168 hours), and time zone.
8. THE Booking_System SHALL maintain an immutable audit log of all changes to Appointments, Technician accounts, and Service_Catalog entries, recording the action, the user who performed it, and the timestamp in UTC.
9. WHEN a Manager views the audit log, THE Booking_System SHALL allow filtering by date range, entity type, and user.

---

### Requirement 10: Service Catalog and Availability Display

**User Story:** As a client, I want to browse available services with clear pricing and duration information, so that I can make an informed booking decision.

#### Acceptance Criteria

1. THE Booking_System SHALL display all active services from the Service_Catalog grouped by category (e.g., Manicure, Pedicure, Nail Art); categories with no active services SHALL be hidden from the client-facing catalog.
2. THE Booking_System SHALL display the name, description (up to 500 characters), price (formatted as a decimal with two decimal places between 0.00 and 99,999.99), and estimated duration in whole minutes for each service.
3. WHEN a client selects a service, THE Booking_System SHALL show only technicians qualified to perform that service.
4. THE Booking_System SHALL display a technician's profile including their name, photo, bio, and average rating (displayed as a decimal to one decimal place on a 1.0–5.0 scale); IF a technician has no submitted reviews, THEN THE Booking_System SHALL display "No ratings yet" in place of a numeric rating.
5. WHEN a service is deactivated by a Manager, THE Booking_System SHALL hide it from the client-facing Service_Catalog and prevent new bookings for that service within 2 seconds of deactivation.
6. WHEN a Manager deactivates a service, THE Booking_System SHALL hide empty categories that result from the deactivation within 2 seconds.

---

### Requirement 11: Ratings and Reviews

**User Story:** As a client, I want to rate my experience after an appointment, so that I can provide feedback and help other clients choose technicians.

#### Acceptance Criteria

1. WHEN an Appointment status is set to "completed," THE Booking_System SHALL send a review request to the client within 10 minutes.
2. WHEN a client initiates a review submission within 30 days of an Appointment's completion, THE Booking_System SHALL allow the client to submit a rating from 1 to 5 stars and an optional text review of up to 300 characters.
3. THE Booking_System SHALL display the average rating for each Technician on their public profile, calculated from all submitted reviews that have not been hidden; the average SHALL be recalculated each time a review is submitted or hidden.
4. IF a client submits a review for an Appointment they have already reviewed, THEN THE Booking_System SHALL reject the duplicate submission and display an error message indicating the Appointment has already been reviewed.
5. IF a Manager hides a review on the grounds that it violates the salon's content policy, THEN THE Booking_System SHALL record the action, the Manager's user ID, and the stated policy violation reason in the audit log.
6. WHEN an Appointment status is set to "completed," THE Booking_System SHALL deliver a review request as an in-app notification to the client within 10 minutes.

---

### Requirement 12: Security and Access Control

**User Story:** As a salon operator, I want the system to enforce role-based access, so that clients, technicians, and managers can only access the features appropriate to their role.

#### Acceptance Criteria

1. WHEN a user successfully authenticates, THE Auth_Service SHALL issue a JSON Web Token (JWT) with an expiry of 60 minutes.
2. WHEN a user successfully authenticates, THE Auth_Service SHALL issue a refresh token with an expiry of 7 days to allow the user to obtain new access tokens without re-authenticating.
3. WHEN a JWT expires, THE Auth_Service SHALL require the user to present a valid, non-expired refresh token to obtain a new JWT.
4. IF a refresh token is expired or invalid, THEN THE Auth_Service SHALL reject the token request and require the user to re-authenticate with their credentials.
5. THE Booking_System SHALL enforce role-based access control such that a Client role cannot access staff schedule management features or any reporting features restricted to staff or managers.
6. THE Booking_System SHALL enforce role-based access control such that a Technician role cannot access Manager-only features, including service catalog management and all reporting features restricted to managers.
7. THE Booking_System SHALL transmit all data over HTTPS using TLS 1.2 or higher.
8. IF a user submits 5 consecutive failed login attempts within 10 minutes, THEN THE Auth_Service SHALL lock the account for 15 minutes and notify the user via the email address registered to that account.
9. WHEN a locked account attempts to log in during the lockout period, THE Auth_Service SHALL return an error response indicating the account is locked and display the remaining lockout duration in minutes.
