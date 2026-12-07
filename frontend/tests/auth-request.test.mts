import assert from 'node:assert/strict'
import test from 'node:test'

import {
  buildAuthHeaders,
  shouldSendIdToken,
} from '../src/lib/auth-request.ts'

test('el ID token solo se envía en POST /auth/profile', () => {
  assert.equal(shouldSendIdToken('/auth/profile', 'POST'), true)
  assert.equal(shouldSendIdToken('/auth/profile?next=/panel', 'POST'), true)
  assert.equal(shouldSendIdToken('/auth/profile/', 'post'), true)

  assert.equal(shouldSendIdToken('/auth/profile', 'GET'), false)
  assert.equal(shouldSendIdToken('/auth/me', 'GET'), false)
  assert.equal(shouldSendIdToken('/auth/me', 'POST'), false)
  assert.equal(shouldSendIdToken('/events', 'POST'), false)
  assert.equal(shouldSendIdToken('/events/event-1/bookings', 'POST'), false)
  assert.equal(shouldSendIdToken('/bookings/booking-1/cancel', 'POST'), false)
  assert.equal(
    shouldSendIdToken('/companies/company-1/events/event-1/expenses', 'POST'),
    false,
  )
  assert.equal(
    shouldSendIdToken('/companies/company-1/bookings/booking-1/attendance', 'POST'),
    false,
  )
  assert.equal(shouldSendIdToken('/clients/client-1/favorites/event-1', 'POST'), false)
  assert.equal(shouldSendIdToken('/clients/client-1/recommendations', 'GET'), false)
  assert.equal(shouldSendIdToken('/events/event-1/reviews', 'POST'), false)
  assert.equal(shouldSendIdToken('/users/user-1', 'PATCH'), false)
})

test('el access token se envía en todas las peticiones autenticadas', () => {
  const headers = buildAuthHeaders('/events', 'GET', 'access-token', 'id-token')
  assert.equal(headers.Authorization, 'Bearer access-token')
  assert.equal(headers['X-Cognito-Id-Token'], undefined)
})

test('el ID token acompaña al access token solo en /auth/profile', () => {
  const profile = buildAuthHeaders(
    '/auth/profile',
    'POST',
    'access-token',
    'id-token',
  )
  assert.equal(profile.Authorization, 'Bearer access-token')
  assert.equal(profile['X-Cognito-Id-Token'], 'id-token')

  for (const [path, method] of [
    ['/auth/me', 'GET'],
    ['/events', 'GET'],
    ['/events/event-1/bookings', 'POST'],
    ['/bookings/booking-1/cancel', 'POST'],
    ['/companies/company-1/finance', 'GET'],
    ['/clients/client-1/favorites', 'GET'],
    ['/clients/client-1/recommendations', 'GET'],
    ['/users/user-1', 'PATCH'],
  ]) {
    const headers = buildAuthHeaders(path, method, 'access-token', 'id-token')
    assert.equal(headers.Authorization, 'Bearer access-token')
    assert.equal(headers['X-Cognito-Id-Token'], undefined)
  }
})

test('nunca se envía el ID token sin access token', () => {
  const headers = buildAuthHeaders('/auth/profile', 'POST', null, 'id-token')
  assert.equal(headers.Authorization, undefined)
  assert.equal(headers['X-Cognito-Id-Token'], undefined)
})

test('no se envía un ID token vacío', () => {
  const headers = buildAuthHeaders('/auth/profile', 'POST', 'access-token', '')
  assert.equal(headers['X-Cognito-Id-Token'], undefined)
})
