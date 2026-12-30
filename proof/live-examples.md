# Live order API examples

Origin https://ctoc-orders-zydj.onrender.com

Synthetic data only. Authorization and idempotency values are omitted. Requests marked A reuse the same key. Times are UTC.

## Private demo session

2026-12-30T13:11:31.082954+00:00 (verification run start, revision c5b07af)

```json
{
  "request": {"method": "POST", "path": "/api/v1/auth/token"},
  "response": {
    "status": 200,
    "headers": {"Cache-Control": "no-store"},
    "body": {"data": {"access_token": "[redacted]", "token_type": "bearer", "expires_in": 1800}}
  }
}
```

Two fresh sessions created distinct orders with the same idempotency key.
The second session initially listed zero orders and received 404 for detail,
edit and cancellation of the first order. The owner could still read it unchanged.
The following earlier order examples illustrate response shapes. Create a new
order in your own session to get an accessible ID.

## Health

2026-12-29T20:04:31.623779+00:00

```json
{
  "request": {
    "method": "GET",
    "path": "/health"
  },
  "response": {
    "status": 200,
    "body": {
      "data": {
        "status": "ok"
      }
    }
  }
}
```

## Create (A)

2026-12-29T20:04:31.986003+00:00

```json
{
  "request": {
    "method": "POST",
    "path": "/api/v1/orders",
    "body": {
      "customer": {
        "name": "Demo Buyer",
        "email": "buyer@example.com"
      },
      "items": [
        {
          "product": "Black tee",
          "quantity": 2,
          "unit_price_paise": 79900
        },
        {
          "product": "Denim jeans",
          "quantity": 1,
          "unit_price_paise": 149900
        }
      ]
    }
  },
  "response": {
    "status": 201,
    "body": {
      "data": {
        "id": "a2739df6-da91-461b-bbe4-edb4907b1469",
        "customer": {
          "name": "Demo Buyer",
          "email": "buyer@example.com"
        },
        "items": [
          {
            "product": "Black tee",
            "quantity": 2,
            "unit_price_paise": 79900
          },
          {
            "product": "Denim jeans",
            "quantity": 1,
            "unit_price_paise": 149900
          }
        ],
        "currency": "INR",
        "total_paise": 309700,
        "status": "PENDING",
        "created_at": "2026-12-29T20:04:32.948042Z",
        "updated_at": "2026-12-29T20:04:32.948042Z"
      }
    },
    "headers": {
      "Location": "/api/v1/orders/a2739df6-da91-461b-bbe4-edb4907b1469"
    }
  }
}
```

## Replay (A)

2026-12-29T20:04:32.095791+00:00

```json
{
  "request": {
    "method": "POST",
    "path": "/api/v1/orders",
    "body": {
      "customer": {
        "name": "Demo Buyer",
        "email": "buyer@example.com"
      },
      "items": [
        {
          "product": "Black tee",
          "quantity": 2,
          "unit_price_paise": 79900
        },
        {
          "product": "Denim jeans",
          "quantity": 1,
          "unit_price_paise": 149900
        }
      ]
    }
  },
  "response": {
    "status": 201,
    "body": {
      "data": {
        "id": "a2739df6-da91-461b-bbe4-edb4907b1469",
        "customer": {
          "name": "Demo Buyer",
          "email": "buyer@example.com"
        },
        "items": [
          {
            "product": "Black tee",
            "quantity": 2,
            "unit_price_paise": 79900
          },
          {
            "product": "Denim jeans",
            "quantity": 1,
            "unit_price_paise": 149900
          }
        ],
        "currency": "INR",
        "total_paise": 309700,
        "status": "PENDING",
        "created_at": "2026-12-29T20:04:32.948042Z",
        "updated_at": "2026-12-29T20:04:32.948042Z"
      }
    },
    "headers": {
      "Location": "/api/v1/orders/a2739df6-da91-461b-bbe4-edb4907b1469",
      "Idempotency-Replayed": "true"
    }
  }
}
```

## List

2026-12-29T20:04:32.203980+00:00

```json
{
  "request": {
    "method": "GET",
    "path": "/api/v1/orders?limit=1&offset=0"
  },
  "response": {
    "status": 200,
    "body": {
      "data": {
        "orders": [
          {
            "id": "a2739df6-da91-461b-bbe4-edb4907b1469",
            "customer": {
              "name": "Demo Buyer",
              "email": "buyer@example.com"
            },
            "items": [
              {
                "product": "Black tee",
                "quantity": 2,
                "unit_price_paise": 79900
              },
              {
                "product": "Denim jeans",
                "quantity": 1,
                "unit_price_paise": 149900
              }
            ],
            "currency": "INR",
            "total_paise": 309700,
            "status": "PENDING",
            "created_at": "2026-12-29T20:04:32.948042Z",
            "updated_at": "2026-12-29T20:04:32.948042Z"
          }
        ],
        "limit": 1,
        "offset": 0
      }
    }
  }
}
```

## Detail

2026-12-29T20:04:32.309246+00:00

```json
{
  "request": {
    "method": "GET",
    "path": "/api/v1/orders/a2739df6-da91-461b-bbe4-edb4907b1469"
  },
  "response": {
    "status": 200,
    "body": {
      "data": {
        "id": "a2739df6-da91-461b-bbe4-edb4907b1469",
        "customer": {
          "name": "Demo Buyer",
          "email": "buyer@example.com"
        },
        "items": [
          {
            "product": "Black tee",
            "quantity": 2,
            "unit_price_paise": 79900
          },
          {
            "product": "Denim jeans",
            "quantity": 1,
            "unit_price_paise": 149900
          }
        ],
        "currency": "INR",
        "total_paise": 309700,
        "status": "PENDING",
        "created_at": "2026-12-29T20:04:32.948042Z",
        "updated_at": "2026-12-29T20:04:32.948042Z"
      }
    }
  }
}
```

## Replace lines

2026-12-29T20:04:32.414204+00:00

```json
{
  "request": {
    "method": "PATCH",
    "path": "/api/v1/orders/a2739df6-da91-461b-bbe4-edb4907b1469",
    "body": {
      "items": [
        {
          "product": "Black tee",
          "quantity": 1,
          "unit_price_paise": 79900
        }
      ]
    }
  },
  "response": {
    "status": 200,
    "body": {
      "data": {
        "id": "a2739df6-da91-461b-bbe4-edb4907b1469",
        "customer": {
          "name": "Demo Buyer",
          "email": "buyer@example.com"
        },
        "items": [
          {
            "product": "Black tee",
            "quantity": 1,
            "unit_price_paise": 79900
          }
        ],
        "currency": "INR",
        "total_paise": 79900,
        "status": "PENDING",
        "created_at": "2026-12-29T20:04:32.948042Z",
        "updated_at": "2026-12-29T20:04:33.390339Z"
      }
    }
  }
}
```

## Cancel

2026-12-29T20:04:32.538807+00:00

```json
{
  "request": {
    "method": "POST",
    "path": "/api/v1/orders/a2739df6-da91-461b-bbe4-edb4907b1469/cancel"
  },
  "response": {
    "status": 200,
    "body": {
      "data": {
        "id": "a2739df6-da91-461b-bbe4-edb4907b1469",
        "customer": {
          "name": "Demo Buyer",
          "email": "buyer@example.com"
        },
        "items": [
          {
            "product": "Black tee",
            "quantity": 1,
            "unit_price_paise": 79900
          }
        ],
        "currency": "INR",
        "total_paise": 79900,
        "status": "CANCELLED",
        "created_at": "2026-12-29T20:04:32.948042Z",
        "updated_at": "2026-12-29T20:04:33.507399Z"
      }
    }
  }
}
```

## Read after cancellation

2026-12-29T20:04:32.650904+00:00

```json
{
  "request": {
    "method": "GET",
    "path": "/api/v1/orders/a2739df6-da91-461b-bbe4-edb4907b1469"
  },
  "response": {
    "status": 200,
    "body": {
      "data": {
        "id": "a2739df6-da91-461b-bbe4-edb4907b1469",
        "customer": {
          "name": "Demo Buyer",
          "email": "buyer@example.com"
        },
        "items": [
          {
            "product": "Black tee",
            "quantity": 1,
            "unit_price_paise": 79900
          }
        ],
        "currency": "INR",
        "total_paise": 79900,
        "status": "CANCELLED",
        "created_at": "2026-12-29T20:04:32.948042Z",
        "updated_at": "2026-12-29T20:04:33.507399Z"
      }
    }
  }
}
```

## Disallowed payment

2026-12-29T20:04:32.753618+00:00

```json
{
  "request": {
    "method": "PATCH",
    "path": "/api/v1/orders/a2739df6-da91-461b-bbe4-edb4907b1469",
    "body": {
      "status": "PAID"
    }
  },
  "response": {
    "status": 409,
    "body": {
      "error": {
        "code": "INVALID_TRANSITION",
        "fields": []
      }
    }
  }
}
```

## Missing bearer token

2026-12-29T20:04:32.885311+00:00

```json
{
  "request": {
    "method": "GET",
    "path": "/api/v1/orders/a2739df6-da91-461b-bbe4-edb4907b1469"
  },
  "response": {
    "status": 401,
    "body": {
      "error": {
        "code": "UNAUTHORIZED",
        "fields": []
      }
    }
  }
}
```
