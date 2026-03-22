from fastapi import FastAPI, HTTPException, Query, Response
from pydantic import BaseModel, Field
from typing import Optional
import math

app = FastAPI()

# ------------------ DATA ------------------

movies = [
    {"id": 1, "title": "Inception", "genre": "Sci-Fi", "price": 200, "available_seats": 50},
    {"id": 2, "title": "Avengers", "genre": "Action", "price": 250, "available_seats": 40},
    {"id": 3, "title": "Titanic", "genre": "Romance", "price": 150, "available_seats": 30},
    {"id": 4, "title": "Joker", "genre": "Drama", "price": 180, "available_seats": 20},
    {"id": 5, "title": "Interstellar", "genre": "Sci-Fi", "price": 220, "available_seats": 35},
]

bookings = []
booking_counter = 1
cart = []

# ------------------ MODELS ------------------

class BookingRequest(BaseModel):
    customer_name: str = Field(min_length=2)
    movie_id: int = Field(gt=0)
    tickets: int = Field(gt=0, le=10)
    booking_type: str = "regular"


class NewMovie(BaseModel):
    title: str = Field(min_length=2)
    genre: str = Field(min_length=2)
    price: int = Field(gt=0)
    available_seats: int = Field(ge=0)


class CheckoutRequest(BaseModel):
    customer_name: str
    booking_type: str = "regular"


# ------------------ HELPERS ------------------

def find_movie(movie_id):
    for movie in movies:
        if movie["id"] == movie_id:
            return movie
    return None


def calculate_price(price, tickets, booking_type):
    total = price * tickets
    if booking_type == "premium":
        total += 100
    return total


# ------------------ BASIC ------------------

@app.get("/")
def home():
    return {"message": "Welcome to Movie Booking System"}


@app.get("/movies")
def get_movies():
    return {"total": len(movies), "movies": movies}


@app.get("/movies/summary")
def summary():
    total_seats = sum(m["available_seats"] for m in movies)
    return {"total_movies": len(movies), "total_seats": total_seats}


@app.get("/movies/{movie_id}")
def get_movie(movie_id: int):
    movie = find_movie(movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")
    return movie


@app.get("/bookings")
def get_bookings():
    return {"total": len(bookings), "bookings": bookings}


# ------------------ BOOKING ------------------

@app.post("/book")
def book_ticket(data: BookingRequest):
    global booking_counter

    movie = find_movie(data.movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")

    if movie["available_seats"] < data.tickets:
        raise HTTPException(status_code=400, detail="Not enough seats")

    movie["available_seats"] -= data.tickets

    total_price = calculate_price(movie["price"], data.tickets, data.booking_type)

    booking = {
        "booking_id": booking_counter,
        "customer_name": data.customer_name,
        "movie": movie["title"],
        "tickets": data.tickets,
        "total_price": total_price
    }

    bookings.append(booking)
    booking_counter += 1

    return booking


# ------------------ FILTER ------------------

@app.get("/movies/filter")
def filter_movies(
    genre: Optional[str] = None,
    max_price: Optional[int] = None
):
    result = movies

    if genre is not None:
        result = [m for m in result if m["genre"].lower() == genre.lower()]

    if max_price is not None:
        result = [m for m in result if m["price"] <= max_price]

    return {"count": len(result), "movies": result}


# ------------------ CRUD ------------------

@app.post("/movies")
def add_movie(data: NewMovie, response: Response):
    for m in movies:
        if m["title"].lower() == data.title.lower():
            raise HTTPException(status_code=400, detail="Duplicate movie")

    new_movie = data.dict()
    new_movie["id"] = len(movies) + 1
    movies.append(new_movie)

    response.status_code = 201
    return new_movie


@app.put("/movies/{movie_id}")
def update_movie(movie_id: int, price: Optional[int] = None):
    movie = find_movie(movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")

    if price is not None:
        movie["price"] = price

    return movie


@app.delete("/movies/{movie_id}")
def delete_movie(movie_id: int):
    movie = find_movie(movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")

    movies.remove(movie)
    return {"message": "Movie deleted"}


# ------------------ CART ------------------

@app.post("/cart/add")
def add_to_cart(movie_id: int, tickets: int = 1):
    movie = find_movie(movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")

    for item in cart:
        if item["movie_id"] == movie_id:
            item["tickets"] += tickets
            return {"message": "Updated cart"}

    cart.append({"movie_id": movie_id, "tickets": tickets})
    return {"message": "Added to cart"}


@app.get("/cart")
def get_cart():
    total = 0
    items = []

    for c in cart:
        movie = find_movie(c["movie_id"])
        price = movie["price"] * c["tickets"]
        total += price

        items.append({
            "movie": movie["title"],
            "tickets": c["tickets"],
            "price": price
        })

    return {"cart": items, "total": total}


@app.post("/cart/checkout")
def checkout(data: CheckoutRequest, response: Response):
    global booking_counter

    if not cart:
        raise HTTPException(status_code=400, detail="Cart is empty")

    result = []

    for c in cart:
        movie = find_movie(c["movie_id"])

        total_price = calculate_price(movie["price"], c["tickets"], data.booking_type)

        booking = {
            "booking_id": booking_counter,
            "customer_name": data.customer_name,
            "movie": movie["title"],
            "tickets": c["tickets"],
            "total_price": total_price
        }

        bookings.append(booking)
        result.append(booking)
        booking_counter += 1

    cart.clear()
    response.status_code = 201

    return {"bookings": result}


# ------------------ SEARCH ------------------

@app.get("/movies/search")
def search_movies(keyword: str):
    result = [
        m for m in movies
        if keyword.lower() in m["title"].lower()
        or keyword.lower() in m["genre"].lower()
    ]

    if not result:
        return {"message": "No movies found"}

    return {"total": len(result), "movies": result}


# ------------------ SORT ------------------

@app.get("/movies/sort")
def sort_movies(sort_by: str = "price", order: str = "asc"):
    if sort_by not in ["price", "title", "genre"]:
        raise HTTPException(status_code=400, detail="Invalid sort field")

    reverse = True if order == "desc" else False

    sorted_movies = sorted(movies, key=lambda x: x[sort_by], reverse=reverse)

    return {"movies": sorted_movies}


# ------------------ PAGINATION ------------------

@app.get("/movies/page")
def paginate(page: int = 1, limit: int = 3):
    start = (page - 1) * limit
    total = len(movies)
    total_pages = math.ceil(total / limit)

    return {
        "page": page,
        "total_pages": total_pages,
        "data": movies[start:start + limit]
    }


# ------------------ BOOKINGS SEARCH ------------------

@app.get("/bookings/search")
def search_bookings(name: str):
    result = [b for b in bookings if name.lower() in b["customer_name"].lower()]
    return {"results": result}


# ------------------ COMBINED ------------------

@app.get("/movies/browse")
def browse(
    keyword: Optional[str] = None,
    sort_by: str = "price",
    order: str = "asc",
    page: int = 1,
    limit: int = 3
):
    result = movies

    # filter
    if keyword:
        result = [m for m in result if keyword.lower() in m["title"].lower()]

    # sort
    reverse = True if order == "desc" else False
    result = sorted(result, key=lambda x: x[sort_by], reverse=reverse)

    # pagination
    start = (page - 1) * limit
    total = len(result)

    return {
        "total": total,
        "page": page,
        "data": result[start:start + limit]
    }