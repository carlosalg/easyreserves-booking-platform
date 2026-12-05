"""Datos de demostración creados a través de la API real.

Uso, con el backend en marcha:

    cd backend
    uv run python scripts/seed_demo.py

Crea una empresa, una clienta, seis eventos, una reserva y un favorito. No
escribe en repositorios por dentro: usa los mismos endpoints que el frontend.
Al reiniciar el backend los datos desaparecen.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import httpx

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
STAMP = datetime.now(timezone.utc).strftime("%y%m%d%H%M%S")
PASSWORDLESS_EMAIL_DOMAIN = "easyreserves.local"


def post(client: httpx.Client, path: str, payload: dict) -> dict:
    response = client.post(path, json=payload)
    if response.status_code >= 400:
        raise SystemExit(f"{path} -> {response.status_code}: {response.text}")
    return response.json()


def main() -> None:
    with httpx.Client(base_url=API_URL, timeout=20) as client:
        try:
            client.get("/health").raise_for_status()
        except httpx.HTTPError as error:
            raise SystemExit(
                f"No se pudo conectar con {API_URL}. Inicia el backend con "
                "'uv run uvicorn app.main:app --reload'. Detalle: {error}"
            ) from error

        company = post(
            client,
            "/users",
            {
                "name": "Casa Sonora",
                "email": f"casa.sonora+{STAMP}@{PASSWORDLESS_EMAIL_DOMAIN}",
                "role": "COMPANY",
                "country": "Colombia",
                "department": "Valle del Cauca",
                "city": "Cali",
                "zone": "San Antonio",
                "owner_name": "Valentina Ospina",
                "tax_id": "900.000.000-1",
                "currency": "COP",
                "bio": "Productora de experiencias íntimas: música, teatro y recorridos por la ciudad.",
            },
        )
        customer = post(
            client,
            "/users",
            {
                "name": "Mariana Ríos",
                "email": f"mariana.rios+{STAMP}@{PASSWORDLESS_EMAIL_DOMAIN}",
                "role": "CLIENT",
                "country": "Colombia",
                "department": "Valle del Cauca",
                "city": "Cali",
                "zone": "Granada",
                "currency": "COP",
                "bio": "Colecciono noches de música y planes que se cuentan al día siguiente.",
            },
        )

        events = [
            {
                "title": "Noche de jazz en el patio",
                "category": "Música",
                "city": "Cali",
                "zone": "San Antonio",
                "price": 85000,
                "capacity": 120,
                "description": "Una noche de jazz en vivo en el patio de una casa del barrio San Antonio. "
                "Tres sets, barra de bebidas y conversación al aire libre.",
                "image": "/posters/jazz.svg",
                "days": 10,
                "hour": 19,
                "minute": 30,
            },
            {
                "title": "Mercado de sabores del Pacífico",
                "category": "Gastronomía",
                "city": "Buenaventura",
                "zone": "Centro",
                "price": 45000,
                "capacity": 220,
                "description": "Cocinas del Pacífico, productores locales y música de marimba. "
                "Incluye degustación de seis preparaciones.",
                "image": "/posters/mercado.svg",
                "days": 17,
                "hour": 11,
                "minute": 0,
            },
            {
                "title": "Sendero de niebla",
                "category": "Naturaleza",
                "city": "Cali",
                "zone": "Pance",
                "price": 60000,
                "capacity": 30,
                "description": "Caminata guiada de cuatro horas por el bosque de niebla. "
                "Cupo pequeño para cuidar el sendero y escuchar el lugar.",
                "image": "/posters/sendero.svg",
                "days": 24,
                "hour": 6,
                "minute": 30,
            },
            {
                "title": "Teatro bajo la cúpula",
                "category": "Cultura",
                "city": "Bogotá",
                "zone": "Candelaria",
                "price": 70000,
                "capacity": 90,
                "description": "Una obra de sala circular sobre lo que se hereda y lo que se elige. "
                "Funciones con aforo limitado.",
                "image": "/posters/teatro.svg",
                "days": 31,
                "hour": 20,
                "minute": 0,
            },
            {
                "title": "Taller de cerámica de autor",
                "category": "Educación",
                "city": "Medellín",
                "zone": "Laureles",
                "price": 120000,
                "capacity": 16,
                "description": "Taller de cuatro horas para modelar, torear y esmaltar una pieza propia. "
                "Incluye materiales y acompañamiento.",
                "image": "/posters/taller.svg",
                "days": 38,
                "hour": 15,
                "minute": 0,
            },
            {
                "title": "Fiesta de barrio: edición aniversario",
                "category": "Entretenimiento",
                "city": "Cali",
                "zone": "Obrero",
                "price": 35000,
                "capacity": 300,
                "description": "Música, comida y vecinos. Una tarde para bailar en la calle y encontrarse "
                "con quienes hace tiempo no ves.",
                "image": "/posters/fiesta.svg",
                "days": 45,
                "hour": 18,
                "minute": 0,
            },
        ]

        created_events = []
        for event in events:
            start = datetime.now(timezone.utc) + timedelta(days=event["days"])
            start = start.replace(hour=event["hour"], minute=event["minute"], second=0, microsecond=0)
            created = post(
                client,
                "/events",
                {
                    "company_id": company["id"],
                    "title": event["title"],
                    "category": event["category"],
                    "date": start.isoformat(),
                    "city": event["city"],
                    "country": "Colombia",
                    "department": "Valle del Cauca"
                    if event["city"] in {"Cali", "Buenaventura"}
                    else None,
                    "zone": event["zone"],
                    "price": event["price"],
                    "currency": "COP",
                    "capacity": event["capacity"],
                    "description": event["description"],
                    "image": event["image"],
                },
            )
            created_events.append(created)

        first = created_events[0]
        booking = post(
            client,
            f"/events/{first['id']}/bookings",
            {"customer_id": customer["id"], "quantity": 2, "kind": "PAREJA"},
        )
        post(client, f"/clients/{customer['id']}/favorites/{created_events[1]['id']}", {})

        print("Datos de demostración creados.")
        print(f"Empresa: {company['name']} · id: {company['id']}")
        print(f"Cliente: {customer['name']} · id: {customer['id']}")
        print(f"Eventos: {len(created_events)}")
        print(f"Reserva: {booking['ticket_code']} · id: {booking['id']}")
        print()
        print("Para entrar en el frontend usa 'Ya tengo cuenta' y pega uno de los identificadores.")


if __name__ == "__main__":
    main()
