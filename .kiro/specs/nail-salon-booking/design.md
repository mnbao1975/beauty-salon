# Design Document: Nail Salon Booking Platform

## Overview

The Nail Salon Booking Platform is a full-stack web application that enables clients to discover services, book appointments with preferred technicians, and manage their salon experience. Salon staff use the same platform to manage daily schedules, walk-ins, and operations.

**Tech Stack**
- Frontend: Next.js 14 (App Router, React Server Components, TypeScript)
- Backend: Python 3.12 / FastAPI
- Database: PostgreSQL 16 (primary store), Redis 7 (caching, session tokens, distributed locks)
- Background Jobs: Celery + Redis broker
- Notifications: SendGrid (email)
- Auth: JWT (access) + opaque refresh tokens, Google OAuth 2.0 via `authlib`
- Deployment target: containerised (Docker Compose / Kubernetes)

### Key Design Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Monorepo vs separate repos | Monorepo (`/frontend`, `/backend`) | Easier cross-cutting changes, shared type contracts |
| API style | REST + OpenAPI 3.1 | Broad tooling support; GraphQL overhead not justified |
| Slot conflict resolution | Optimistic locking + Redis distributed lock | Prevents double-booking without serialising all reads |
| Background jobs | Celery | Mature Python ecosystem; handles retries, scheduling |
| Notification retry | Celery `max_retries=3` with exponential back-off | Meets 60-second SLA with resilience |
| GDPR deletion | Soft-delete + async anonymisation job | Meets 30-day window; preserves referential integrity |
| Audit log | Immutable append-only table, no UPDATE/DELETE | Tamper-evident; queryable by date/entity/user |

---

## Architecture

### High-Level System Diagram

```mermaid
graph TD
    subgraph Client Browser
        NextApp[Next.js App]
    end

    subgraph API Layer
        FastAPI[FastAPI Service]
        AuthSvc[Auth Service]
    end

    subgraph Data Layer
        PG[(PostgreSQL)]
        Redis[(Redis)]
    end

    subgraph Background Workers
        Celery[Celery Workers]
    end

    subgraph External Services
        Google[Google OAuth 2.0]
        SendGrid[SendGrid Email]
    end

    NextApp -->|HTTPS / REST| FastAPI
    NextApp -->|HTTPS / REST| AuthSvc
    FastAPI --> PG
    FastAPI --> Redis
    FastAPI -->|enqueue tasks| Celery
    AuthSvc --> PG
    AuthSvc --> Redis
    AuthSvc --> Google
    Celery --> PG
    Celery --> Redis
    Celery --> SendGrid
```

### Request Flow — Booking Creation

```mermaid
sequenceDiagram
    participant C as Client (Browser)
    participant N as Next.js
    participant F as FastAPI
    participant R as Redis Lock
    participant P as PostgreSQL
    participant Q as Celery Queue

    C->>N: POST /api/bookings
    N->>F: POST /v1/bookings (JWT)
    F->>R: SETNX lock:slot:{tech_id}:{slot_start}
    alt Lock acquired
        F->>P: INSERT appointment (status=confirmed)
        F->>R: DEL lock
        F->>Q: enqueue confirmation_email
        F->>Q: enqueue technician_dashboard_notify
        F-->>N: 201 Created
    else Lock not acquired (race condition)
        F-->>N: 409 Conflict – slot no longer available
    end
    N-->>C: response
```

### Deployment Architecture

```mermaid
graph LR
    LB[Load Balancer / Nginx] --> NextJS1[Next.js Pod 1]
    LB --> NextJS2[Next.js Pod 2]
    LB --> API1[FastAPI Pod 1]
    LB --> API2[FastAPI Pod 2]
    API1 & API2 --> PG_Primary[(PG Primary)]
    PG_Primary --> PG_Replica[(PG Read Replica)]
    API1 & API2 --> Redis_Cluster[(Redis Cluster)]
    Worker1[Celery Worker 1] & Worker2[Celery Worker 2] --> Redis_Cluster
    Worker1 & Worker2 --> PG_Primary
```

---

## Components and Interfaces

### Backend Services

#### Auth Service (`/v1/auth`)

Handles registration, login, OAuth, token lifecycle, and account lockout.

| Endpoint | Method | Description |
|---|---|---|
| `/v1/auth/register` | POST | Email/password registration |
| `/v1/auth/login` | POST | Email/password login → JWT + refresh token |
| `/v1/auth/google` | GET | Initiate Google OAuth flow |
| `/v1/auth/google/callback` | GET | OAuth callback, issue tokens |
| `/v1/auth/refresh` | POST | Exchange refresh token for new JWT |
| `/v1/auth/logout` | POST | Revoke refresh token |
| `/v1/auth/password-reset/request` | POST | Send reset link |
| `/v1/auth/password-reset/confirm` | POST | Apply new password |
| `/v1/auth/verify-email` | GET | Confirm email via token |

#### Booking Service (`/v1/bookings`)

Core appointment lifecycle management.

| Endpoint | Method | Description |
|---|---|---|
| `/v1/bookings` | POST | Create appointment (with distributed lock) |
| `/v1/bookings/{id}` | GET | Retrieve appointment |
| `/v1/bookings/{id}` | PATCH | Update status (check-in, complete, cancel) |
| `/v1/bookings/{id}/reschedule` | POST | Reschedule to new slot |
| `/v1/bookings/{id}/cancel` | POST | Cancel with optional reason |
| `/v1/bookings/availability` | GET | Query available slots for service + technician + date |

#### Client Service (`/v1/clients`)

Client profile, preferences, history, and reviews.

| Endpoint | Method | Description |
|---|---|---|
| `/v1/clients/me` | GET / PATCH | Get or update own profile |
| `/v1/clients/me/preferred-technicians` | GET / POST / DELETE | Manage preferred technicians list |
| `/v1/clients/me/appointments` | GET | Booking history (paginated, sorted desc) |
| `/v1/clients/me/notifications` | GET | In-app notifications |
| `/v1/clients/{id}/profile` | GET | Staff view of client profile + last 5 appts |
| `/v1/clients/me/delete` | POST | Initiate GDPR account deletion |

#### Technician Service (`/v1/technicians`)

Schedule management, availability blocks, and client notes.

| Endpoint | Method | Description |
|---|---|---|
| `/v1/technicians` | GET | List technicians (with qualification filter) |
| `/v1/technicians/{id}` | GET | Public profile (name, photo, bio, rating) |
| `/v1/technicians/{id}/schedule` | GET | Daily timeline view |
| `/v1/technicians/{id}/availability` | POST / DELETE | Block / unblock time slots |
| `/v1/technicians/{id}/notes/{client_id}` | GET / PUT | Service notes for a client |

#### Walk-In Service (`/v1/walk-ins`)

Quick registration and wait-list management.

| Endpoint | Method | Description |
|---|---|---|
| `/v1/walk-ins` | POST | Create walk-in appointment |
| `/v1/walk-ins/{id}/assign` | PATCH | Override technician assignment |
| `/v1/walk-ins/waiting-list` | GET | Current wait list with estimated times |
| `/v1/walk-ins/{id}/remove` | DELETE | Remove from waiting list |

#### Manager Service (`/v1/admin`)

Operations, reporting, and configuration.

| Endpoint | Method | Description |
|---|---|---|
| `/v1/admin/technicians` | POST / PATCH | Create / update technician accounts |
| `/v1/admin/technicians/{id}/deactivate` | POST | Deactivate (requires resolving future appts) |
| `/v1/admin/services` | POST / PATCH | Manage service catalog |
| `/v1/admin/services/{id}/deactivate` | POST | Deactivate service |
| `/v1/admin/dashboard` | GET | Daily operations summary |
| `/v1/admin/reports/revenue` | GET | Revenue report (filterable, CSV export) |
| `/v1/admin/settings` | GET / PATCH | Business hours, cancellation policy, timezone |
| `/v1/admin/audit-log` | GET | Filtered audit log |
| `/v1/admin/reviews/{id}/hide` | POST | Hide review with policy reason |

#### Notification Service (internal, Celery tasks)

Not directly exposed via HTTP. Triggered by Celery tasks enqueued by other services.

Tasks:
- `send_confirmation_email(appointment_id)`
- `send_reminder_email(appointment_id, hours_before)`
- `send_cancellation_notification(appointment_id)`
- `send_review_request(appointment_id)`
- `notify_technician_dashboard(appointment_id, event_type)`
- `schedule_reminders(appointment_id)` — schedules the 24h and 2h reminder tasks via Celery ETA

### Frontend Components (Next.js)

```
app/
├── (public)/
│   ├── page.tsx                  # Landing / service catalog
│   ├── services/page.tsx         # Browse services
│   └── technicians/[id]/page.tsx # Technician public profile
├── (auth)/
│   ├── login/page.tsx
│   ├── register/page.tsx
│   └── reset-password/page.tsx
├── (client)/
│   ├── dashboard/page.tsx        # Client home
│   ├── book/
│   │   ├── service/page.tsx      # Step 1
│   │   ├── datetime/page.tsx     # Step 2
│   │   ├── technician/page.tsx   # Step 3
│   │   └── confirm/page.tsx      # Step 4
│   ├── appointments/page.tsx     # History + re-book
│   └── profile/page.tsx
├── (technician)/
│   ├── schedule/page.tsx         # Timeline view
│   └── clients/[id]/page.tsx     # Client profile + notes
├── (staff)/
│   ├── walk-ins/page.tsx         # Walk-in dashboard
│   └── dashboard/page.tsx
└── (admin)/
    ├── technicians/page.tsx
    ├── services/page.tsx
    ├── reports/page.tsx
    ├── settings/page.tsx
    └── audit-log/page.tsx
```

---

## Data Models

### Entity Relationship Diagram

```mermaid
erDiagram
    CLIENT {
        uuid id PK
        string email UK
        string password_hash
        string google_sub UK
        string name
        string phone
        bool email_notifications
        string role
        bool email_verified
        timestamp email_verified_at
        timestamp locked_until
        int failed_login_attempts
        timestamp gdpr_deletion_requested_at
        timestamp created_at
        timestamp updated_at
    }

    TECHNICIAN {
        uuid id PK
        uuid user_id FK
        string name
        string photo_url
        string bio
        bool is_active
        timestamp created_at
        timestamp updated_at
    }

    SERVICE {
        uuid id PK
        string name
        string description
        string category
        decimal price
        int duration_minutes
        bool is_active
        timestamp created_at
        timestamp updated_at
    }

    TECHNICIAN_SERVICE {
        uuid technician_id FK
        uuid service_id FK
    }

    APPOINTMENT {
        uuid id PK
        uuid client_id FK
        uuid technician_id FK
        uuid service_id FK
        timestamp start_time
        timestamp end_time
        string status
        string client_note
        string cancellation_reason
        decimal fee_charged
        int version
        timestamp created_at
        timestamp updated_at
    }

    PREFERRED_TECHNICIAN {
        uuid client_id FK
        uuid technician_id FK
        timestamp added_at
    }

    AVAILABILITY_BLOCK {
        uuid id PK
        uuid technician_id FK
        timestamp start_time
        timestamp end_time
        string reason
        timestamp created_at
    }

    REVIEW {
        uuid id PK
        uuid appointment_id FK
        uuid client_id FK
        uuid technician_id FK
        int rating
        string text
        bool is_hidden
        string hidden_reason
        uuid hidden_by FK
        timestamp created_at
    }

    NOTIFICATION {
        uuid id PK
        uuid client_id FK
        uuid appointment_id FK
        string type
        string channel
        string status
        int retry_count
        timestamp scheduled_at
        timestamp sent_at
        timestamp created_at
    }

    AUDIT_LOG {
        uuid id PK
        string entity_type
        uuid entity_id
        string action
        uuid performed_by FK
        jsonb before_state
        jsonb after_state
        timestamp created_at
    }

    BUSINESS_SETTINGS {
        uuid id PK
        jsonb business_hours
        int cancellation_window_hours
        string timezone
        timestamp updated_at
        uuid updated_by FK
    }

    WALK_IN {
        uuid id PK
        string client_name
        string phone
        uuid technician_id FK
        uuid service_id FK
        string status
        timestamp arrived_at
        timestamp created_at
    }

    REFRESH_TOKEN {
        uuid id PK
        uuid user_id FK
        string token_hash
        timestamp expires_at
        bool revoked
        timestamp created_at
    }

    CLIENT ||--o{ APPOINTMENT : "books"
    CLIENT ||--o{ PREFERRED_TECHNICIAN : "has"
    CLIENT ||--o{ REVIEW : "writes"
    CLIENT ||--o{ NOTIFICATION : "receives"
    TECHNICIAN ||--o{ APPOINTMENT : "performs"
    TECHNICIAN ||--o{ TECHNICIAN_SERVICE : "qualified for"
    TECHNICIAN ||--o{ AVAILABILITY_BLOCK : "blocks"
    TECHNICIAN ||--o{ REVIEW : "receives"
    SERVICE ||--o{ APPOINTMENT : "used in"
    SERVICE ||--o{ TECHNICIAN_SERVICE : "performed by"
    APPOINTMENT ||--o| REVIEW : "generates"
    APPOINTMENT ||--o{ NOTIFICATION : "triggers"
```

### Key Schema Notes

**`appointments.status`** — allowed values: `pending`, `confirmed`, `checked_in`, `completed`, `cancelled`, `no_show`

**`appointments.version`** — integer incremented on every update; used for optimistic locking to detect concurrent modifications.

**`notifications.type`** — `confirmation`, `reminder_24h`, `reminder_2h`, `cancellation`, `reschedule`, `review_request`

**`notifications.channel`** — `email`, `in_app`

**`notifications.status`** — `pending`, `sent`, `failed`, `suppressed`

**`audit_log`** — append-only; no UPDATE or DELETE permissions granted to the application role. `before_state` / `after_state` stored as JSONB snapshots.

**`business_settings.business_hours`** — JSONB structure:
```json
{
  "monday":    { "open": "09:00", "close": "19:00", "closed": false },
  "tuesday":   { "open": "09:00", "close": "19:00", "closed": false },
  "wednesday": { "open": "09:00", "close": "19:00", "closed": false },
  "thursday":  { "open": "09:00", "close": "19:00", "closed": false },
  "friday":    { "open": "09:00", "close": "20:00", "closed": false },
  "saturday":  { "open": "10:00", "close": "18:00", "closed": false },
  "sunday":    { "closed": true }
}
```

### PostgreSQL Indexes

```sql
-- Appointment availability queries (hot path)
CREATE INDEX idx_appointments_technician_time
    ON appointments (technician_id, start_time, end_time)
    WHERE status NOT IN ('cancelled', 'no_show');

-- Client history
CREATE INDEX idx_appointments_client_time
    ON appointments (client_id, start_time DESC);

-- Notification scheduling
CREATE INDEX idx_notifications_scheduled
    ON notifications (scheduled_at, status)
    WHERE status = 'pending';

-- Audit log filtering
CREATE INDEX idx_audit_log_entity
    ON audit_log (entity_type, entity_id, created_at DESC);

CREATE INDEX idx_audit_log_user
    ON audit_log (performed_by, created_at DESC);

-- Preferred technicians lookup
CREATE UNIQUE INDEX idx_preferred_tech
    ON preferred_technicians (client_id, technician_id);
```

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Preferred Technician List Capacity Invariant

*For any* client profile and any sequence of add/remove operations on the preferred technicians list, the list size SHALL never exceed 5 entries; any attempt to add a sixth entry SHALL be rejected and the list SHALL remain unchanged.

**Validates: Requirements 2.1**

---

### Property 2: Slot Availability Consistency

*For any* technician, service duration, and date, every time slot returned as available by the availability query SHALL have no overlapping confirmed or checked-in appointment occupying the full service duration, and SHALL fall within the salon's configured business hours.

**Validates: Requirements 3.2, 3.8**

---

### Property 3: Booking Race Condition Safety

*For any* two concurrent booking requests targeting the same technician slot, exactly one SHALL succeed with status `confirmed` and the other SHALL receive a conflict error; the resulting appointment count for that slot SHALL be exactly 1.

**Validates: Requirements 3.3**

---

### Property 4: Notification Channel Preference Respect

*For any* client with email reminders enabled, every reminder notification SHALL be sent via email; for any client who has opted out of email reminders, no reminder email SHALL be sent.

**Validates: Requirements 8.3, 8.4**

---

### Property 5: Cancellation Policy Enforcement

*For any* appointment cancellation request, if the request timestamp is at least 24 hours before the appointment's scheduled start time, the cancellation SHALL be processed at no charge; if the request timestamp is less than 24 hours before the start time, the system SHALL require explicit client confirmation before processing the cancellation.

**Validates: Requirements 7.1, 7.2, 7.3**

---

### Property 6: Appointment Status Transition Validity

*For any* appointment in any state, the system SHALL only accept status transitions along the valid directed graph: `confirmed → checked_in → completed` and `confirmed → cancelled`; any attempt to transition to a state not reachable from the current state SHALL be rejected with an error.

**Validates: Requirements 6.3, 6.4**

---

### Property 7: Review Uniqueness Per Appointment

*For any* appointment that has already received a review from a client, any subsequent review submission for the same appointment by the same client SHALL be rejected with an error; the existing review SHALL remain unchanged.

**Validates: Requirements 11.4**

---

### Property 8: Average Rating Recalculation Consistency

*For any* technician and any set of non-hidden reviews, the displayed average rating SHALL equal the arithmetic mean of all non-hidden review ratings for that technician, rounded to one decimal place; the average SHALL be recalculated each time a review is submitted or hidden.

**Validates: Requirements 11.3, 10.4**

---

### Property 9: Slot Release on Cancellation

*For any* cancelled appointment, the previously occupied time slot SHALL appear as available in subsequent availability queries for the same technician and overlapping time range.

**Validates: Requirements 7.5**

---

### Property 10: Preferred Technician Availability Search Bounds

*For any* preferred technician with no available slots on the requested date, the system's forward search SHALL return at most 3 future dates, each within 90 calendar days of the requested date, on which the technician has at least one open slot; if no such dates exist within 90 days, the system SHALL return an empty result with an appropriate message.

**Validates: Requirements 2.3**

---

### Property 11: Earliest-Slot Technician Assignment

*For any* set of technicians with varying availability, the auto-assigned technician (for "Any Technician" booking or walk-in assignment) SHALL be the technician with the earliest available slot; when two or more technicians share the same earliest slot, the technician whose name comes first alphabetically SHALL be selected.

**Validates: Requirements 2.4, 5.2**

---

### Property 12: Appointment History Completeness and Ordering

*For any* client with one or more completed appointments, the booking history endpoint SHALL return all past appointments containing service name, technician name, date, and notes, sorted strictly by date in descending order.

**Validates: Requirements 4.1, 4.2**

---

### Property 13: Service Catalog Qualification Filter

*For any* service selected during booking, the system SHALL display only technicians who are qualified to perform that service; no unqualified technician SHALL appear in the results.

**Validates: Requirements 10.3**

---

### Property 14: Service Catalog Category Visibility

*For any* state of the service catalog, the client-facing view SHALL group active services by category and SHALL hide any category that contains no active services.

**Validates: Requirements 10.1, 10.6**

---

### Property 15: Service Price and Duration Validation

*For any* service creation or update request, the system SHALL accept a price in the range [0.01, 9999.99] and a duration in the range [1, 480] minutes; any value outside these ranges SHALL be rejected with a validation error.

**Validates: Requirements 9.2**

---

### Property 16: Technician Deactivation Blocked by Future Appointments

*For any* technician with one or more future confirmed appointments, a deactivation request SHALL be blocked and the system SHALL display the count of unresolved appointments; deactivation SHALL only complete after all future appointments are reassigned or cancelled.

**Validates: Requirements 9.3, 9.4**

---

### Property 17: Audit Log Completeness

*For any* mutating operation on an appointment, technician account, or service catalog entry, the system SHALL create an immutable audit log entry recording the action type, the entity affected, the user who performed the action, and the UTC timestamp; no audit log entry SHALL ever be modified or deleted.

**Validates: Requirements 9.8**

---

### Property 18: JWT and Refresh Token Lifecycle

*For any* successful authentication, the issued JWT SHALL have an expiry of exactly 60 minutes and the issued refresh token SHALL have an expiry of exactly 7 days; a new JWT SHALL only be issued when a valid, non-expired, non-revoked refresh token is presented; an expired or revoked refresh token SHALL be rejected and require full re-authentication.

**Validates: Requirements 12.1, 12.2, 12.3, 12.4**

---

### Property 19: Role-Based Access Control Enforcement

*For any* request to a role-restricted endpoint, the system SHALL reject the request with a 403 Forbidden response if the authenticated user's role does not have permission for that endpoint; a Client role SHALL NOT access staff schedule or reporting features, and a Technician role SHALL NOT access Manager-only features.

**Validates: Requirements 12.5, 12.6**

---

### Property 20: Account Lockout After Repeated Failed Logins

*For any* account that receives 5 consecutive failed login attempts within a 10-minute window, the system SHALL lock the account for 15 minutes; during the lockout period, any login attempt SHALL return an error indicating the account is locked and the remaining lockout duration in minutes.

**Validates: Requirements 12.8, 12.9**

---

### Property 21: Notification Suppression on Cancellation or Reschedule

*For any* appointment that is cancelled or rescheduled, all pending reminder notifications for that appointment SHALL be suppressed and SHALL NOT be delivered to the client.

**Validates: Requirements 8.7**

---

### Property 22: Review Submission Window and Content Validation

*For any* review submission, the system SHALL accept it only if it is submitted within 30 days of the appointment's completion date, the rating is an integer in [1, 5], and the optional text is at most 300 characters; any submission outside these constraints SHALL be rejected.

**Validates: Requirements 11.2**

---

### Property 23: Technician Notes Round-Trip Persistence

*For any* client and any note text saved by a technician, retrieving the client's profile SHALL return the most recently saved note text unchanged.

**Validates: Requirements 4.5**

---

### Property 24: Notification Failure Does Not Affect Appointment

*For any* notification delivery failure after a booking is confirmed, the appointment record SHALL remain in `confirmed` status and SHALL be unchanged; the failed notification SHALL be marked as pending for retry.

**Validates: Requirements 3.6**

---

## Error Handling

### Error Response Format

All API errors follow a consistent JSON envelope:

```json
{
  "error": {
    "code": "SLOT_CONFLICT",
    "message": "The selected time slot is no longer available.",
    "details": {},
    "request_id": "req_abc123"
  }
}
```

### Error Code Catalogue

| HTTP Status | Error Code | Trigger |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Request body fails schema validation |
| 400 | `INVALID_EMAIL` | Email does not conform to RFC 5322 |
| 400 | `WEAK_PASSWORD` | Password shorter than 8 characters |
| 400 | `OUTSIDE_BUSINESS_HOURS` | Slot falls outside configured hours |
| 400 | `BUSINESS_HOURS_NOT_CONFIGURED` | No business hours set |
| 400 | `DUPLICATE_REVIEW` | Client already reviewed this appointment |
| 400 | `PREFERRED_TECH_LIMIT` | Attempt to add 6th preferred technician |
| 400 | `INVALID_STATUS_TRANSITION` | Illegal appointment status change |
| 401 | `UNAUTHENTICATED` | Missing or invalid JWT |
| 401 | `TOKEN_EXPIRED` | JWT has expired |
| 401 | `REFRESH_TOKEN_INVALID` | Refresh token expired or revoked |
| 403 | `FORBIDDEN` | Role does not permit this action |
| 403 | `ACCOUNT_LOCKED` | Account locked due to failed login attempts |
| 404 | `NOT_FOUND` | Resource does not exist |
| 409 | `EMAIL_ALREADY_EXISTS` | Registration with duplicate email |
| 409 | `SLOT_CONFLICT` | Race condition — slot taken |
| 409 | `TECHNICIAN_HAS_FUTURE_APPOINTMENTS` | Deactivation blocked |
| 422 | `LATE_CANCELLATION_UNCONFIRMED` | Late cancel without explicit confirmation |
| 429 | `RATE_LIMITED` | Too many requests |
| 500 | `INTERNAL_ERROR` | Unexpected server error |
| 503 | `SERVICE_UNAVAILABLE` | Dependency (DB, Redis) unreachable |

### Resilience Patterns

**Distributed Lock (Redis SETNX)**
- Lock key: `lock:slot:{technician_id}:{slot_start_iso}`
- TTL: 10 seconds (auto-release on crash)
- On failure to acquire: return `409 SLOT_CONFLICT` immediately

**Notification Retry (Celery)**
- `max_retries=3`, back-off: 30s → 2m → 10m
- On final failure: set `notifications.status = 'failed'`, add client to staff review queue
- Pending reminders suppressed when appointment is cancelled/rescheduled via Celery task revocation

**Optimistic Locking (PostgreSQL)**
- `appointments.version` incremented on every UPDATE
- Concurrent writers check `WHERE version = :expected_version`; mismatch raises `409`

**GDPR Deletion**
- Soft-delete: set `gdpr_deletion_requested_at = NOW()`
- Async Celery task runs within 30 days: nullifies PII fields (`name`, `email`, `phone`, `google_sub`), replaces with `[DELETED]` sentinel
- Appointment records retained for financial/audit purposes with anonymised client reference

**Account Lockout**
- Track `failed_login_attempts` and `locked_until` on the `clients` table
- On 5th consecutive failure within 10 minutes: set `locked_until = NOW() + 15 minutes`, enqueue lockout notification email
- On successful login: reset counter to 0

---

## Testing Strategy

### Dual Testing Approach

The platform uses both **unit/example-based tests** and **property-based tests** to achieve comprehensive correctness coverage.

### Property-Based Testing

**Library**: [`hypothesis`](https://hypothesis.readthedocs.io/) (Python) for backend; [`fast-check`](https://fast-check.dev/) (TypeScript) for frontend logic utilities.

**Configuration**: Minimum 100 iterations per property test (`@settings(max_examples=100)`).

**Tag format**: Each property test is tagged with a comment:
```python
# Feature: nail-salon-booking, Property N: <property_text>
```

Properties to implement as automated tests (mapped to design properties above):

| Property | Test Target | Library |
|---|---|---|
| P1: Preferred tech list capacity | `PreferredTechnicianService.add()` | hypothesis |
| P2: Slot availability consistency | `AvailabilityService.get_slots()` | hypothesis |
| P3: Booking race condition safety | `BookingService.create()` with concurrent threads | hypothesis + threading |
| P4: Notification channel preference | `NotificationService.dispatch()` — verify email sent when opted in, no email sent when opted out | hypothesis |
| P5: Cancellation policy enforcement | `BookingService.cancel()` | hypothesis |
| P6: Appointment status transitions | `AppointmentStateMachine.transition()` | hypothesis |
| P7: Review uniqueness | `ReviewService.submit()` | hypothesis |
| P8: Average rating recalculation | `TechnicianService.get_average_rating()` | hypothesis |
| P9: Slot release on cancellation | `AvailabilityService` after cancel | hypothesis |
| P10: Preferred tech search bounds | `AvailabilityService.next_available_dates()` | hypothesis |
| P11: Earliest-slot technician assignment | `AssignmentService.select_technician()` | hypothesis |
| P12: Appointment history ordering | `ClientService.get_history()` | hypothesis |
| P13: Service catalog qualification filter | `TechnicianService.get_qualified()` | hypothesis |
| P14: Service catalog category visibility | `CatalogService.get_client_view()` | hypothesis |
| P15: Service price/duration validation | `ServiceValidator.validate()` | hypothesis |
| P16: Technician deactivation blocked | `AdminService.deactivate_technician()` | hypothesis |
| P17: Audit log completeness | `AuditLogService.record()` | hypothesis |
| P18: JWT and refresh token lifecycle | `AuthService.issue_tokens()` / `refresh()` | hypothesis |
| P19: RBAC enforcement | `AuthMiddleware.check_permission()` | hypothesis |
| P20: Account lockout | `AuthService.login()` | hypothesis |
| P21: Notification suppression on cancel | `NotificationService.suppress_pending()` | hypothesis |
| P22: Review submission validation | `ReviewService.validate_submission()` | hypothesis |
| P23: Technician notes round-trip | `TechnicianService.save_notes()` | hypothesis |
| P24: Notification failure safety | `BookingService.create()` with mocked failure | hypothesis |

### Unit / Example-Based Tests

Focus areas:
- Auth flows: registration, login, OAuth callback, token refresh, lockout
- Booking wizard step validation (service → datetime → technician → confirm)
- Walk-in auto-assignment logic (earliest slot, alphabetical tie-break)
- Business hours validation (slot inside/outside hours, unconfigured state)
- GDPR anonymisation job correctness
- Audit log write on every mutating operation
- Revenue report CSV export format

### Integration Tests

- Full booking flow end-to-end (PostgreSQL + Redis in Docker)
- Notification delivery via SendGrid sandbox
- Google OAuth callback with mocked provider
- Celery task execution (reminder scheduling, GDPR job)
- Concurrent booking requests (race condition under load)

### Frontend Tests

- Booking wizard step navigation and state management (React Testing Library)
- Preferred technician UI: add/remove, limit enforcement
- Role-based route protection (redirect on unauthorised access)
- Availability calendar rendering with mocked API responses

### Performance Targets

| Scenario | Target |
|---|---|
| Availability query response | < 2 seconds (Req 3.2) |
| Booking confirmation | < 60 seconds for notification delivery |
| Technician dashboard notification | < 10 seconds (Req 3.5) |
| Walk-in assignment notification | < 5 seconds (Req 5.3) |
| Service deactivation propagation | < 2 seconds (Req 10.5) |
