"""
Library Management System
File: library_system.py
Description:
  - A console-based Library Management System written in Python.
  - Includes a descriptive sample dataset of books (title, author, ISBN, year, copies, category, description).
  - Features: list books, search (title/author/ISBN/category), add/remove books, register members, borrow/return books, issue history, due dates & fine calculation, save/load to JSON.
  - Designed for clarity and easy extension (can be converted to GUI or web app later).
"""

import json
import datetime
import uuid
import os
from typing import List, Dict, Optional

DATA_FILE = "library_data.json"
FINE_PER_DAY = 5  # currency units per day after due date


class Book:
    def __init__(self, title: str, author: str, isbn: str, year: int, copies: int, category: str, description: str = ""):
        self.id = str(uuid.uuid4())
        self.title = title
        self.author = author
        self.isbn = isbn
        self.year = year
        self.copies = copies
        self.category = category
        self.description = description

    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "title": self.title,
            "author": self.author,
            "isbn": self.isbn,
            "year": self.year,
            "copies": self.copies,
            "category": self.category,
            "description": self.description,
        }

    @staticmethod
    def from_dict(d: Dict):
        b = Book(d["title"], d["author"], d["isbn"], d["year"], d["copies"], d.get("category", ""), d.get("description", ""))
        b.id = d.get("id", b.id)
        return b


class Member:
    def __init__(self, name: str, email: str):
        self.id = str(uuid.uuid4())
        self.name = name
        self.email = email
        self.joined = datetime.date.today().isoformat()
        self.borrowed: List[Dict] = []  # list of {book_id, borrow_date, due_date}

    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "joined": self.joined,
            "borrowed": self.borrowed,
        }

    @staticmethod
    def from_dict(d: Dict):
        m = Member(d["name"], d["email"])
        m.id = d.get("id", m.id)
        m.joined = d.get("joined", m.joined)
        m.borrowed = d.get("borrowed", [])
        return m


class Library:
    def __init__(self):
        self.books: Dict[str, Book] = {}
        self.members: Dict[str, Member] = {}
        self.history: List[Dict] = []

    # ---------- Persistence ----------
    def save(self, filename: str = DATA_FILE):
        payload = {
            "books": [b.to_dict() for b in self.books.values()],
            "members": [m.to_dict() for m in self.members.values()],
            "history": self.history,
        }
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

    def load(self, filename: str = DATA_FILE):
        if not os.path.exists(filename):
            return
        with open(filename, "r", encoding="utf-8") as f:
            payload = json.load(f)
        self.books = {b["id"]: Book.from_dict(b) for b in payload.get("books", [])}
        self.members = {m["id"]: Member.from_dict(m) for m in payload.get("members", [])}
        self.history = payload.get("history", [])

    # ---------- Book management ----------
    def add_book(self, book: Book):
        existing = next((b for b in self.books.values() if b.isbn == book.isbn), None)
        if existing:
            existing.copies += book.copies
            return existing.id
        self.books[book.id] = book
        return book.id

    def remove_book(self, book_id: str) -> bool:
        if book_id in self.books:
            del self.books[book_id]
            return True
        return False

    def list_books(self) -> List[Book]:
        return sorted(self.books.values(), key=lambda b: b.title.lower())

    def search_books(self, query: str, field: str = "any") -> List[Book]:
        q = query.lower()
        found = []
        for b in self.books.values():
            if field == "any":
                if q in b.title.lower() or q in b.author.lower() or q in b.isbn.lower() or q in b.category.lower() or q in b.description.lower():
                    found.append(b)
            elif field == "title" and q in b.title.lower():
                found.append(b)
            elif field == "author" and q in b.author.lower():
                found.append(b)
            elif field == "isbn" and q in b.isbn.lower():
                found.append(b)
            elif field == "category" and q in b.category.lower():
                found.append(b)
        return found

    # ---------- Member management ----------
    def register_member(self, member: Member) -> str:
        self.members[member.id] = member
        return member.id

    def find_member_by_email(self, email: str) -> Optional[Member]:
        email = email.lower()
        return next((m for m in self.members.values() if m.email.lower() == email), None)

    # ---------- Borrow & Return ----------
    def borrow_book(self, member_id: str, book_id: str, days: int = 14) -> bool:
        member = self.members.get(member_id)
        book = self.books.get(book_id)
        if not member or not book or book.copies <= 0:
            return False
        borrow_date = datetime.date.today()
        due_date = borrow_date + datetime.timedelta(days=days)
        record = {"book_id": book_id, "borrow_date": borrow_date.isoformat(), "due_date": due_date.isoformat()}
        member.borrowed.append(record)
        book.copies -= 1
        self.history.append({"action": "borrow", "member_id": member_id, "book_id": book_id, "date": borrow_date.isoformat(), "due_date": due_date.isoformat()})
        return True

    def return_book(self, member_id: str, book_id: str) -> Dict:
        member = self.members.get(member_id)
        book = self.books.get(book_id)
        if not member or not book:
            return {"success": False, "error": "Member or book not found"}
        borrowed_record = next((r for r in member.borrowed if r["book_id"] == book_id), None)
        if not borrowed_record:
            return {"success": False, "error": "This member did not borrow this book"}
        member.borrowed.remove(borrowed_record)
        book.copies += 1
        return_date = datetime.date.today()
        due_date = datetime.date.fromisoformat(borrowed_record["due_date"])
        late_days = (return_date - due_date).days
        fine = FINE_PER_DAY * late_days if late_days > 0 else 0
        self.history.append({"action": "return", "member_id": member_id, "book_id": book_id, "date": return_date.isoformat(), "fine": fine})
        return {"success": True, "fine": fine, "late_days": max(0, late_days)}

    # ---------- Reporting ----------
    def overdue_books(self) -> List[Dict]:
        today = datetime.date.today()
        out = []
        for m in self.members.values():
            for r in m.borrowed:
                due = datetime.date.fromisoformat(r["due_date"])
                if due < today:
                    out.append({"member": m, "record": r, "days_overdue": (today - due).days})
        return out

    def member_history(self, member_id: str) -> List[Dict]:
        return [h for h in self.history if h.get("member_id") == member_id]


# ---------- Sample dataset ----------
SAMPLE_BOOKS = [
    Book("To Kill a Mockingbird", "Harper Lee", "9780061120084", 1960, 3, "Fiction", "A novel about racial injustice in the Deep South."),
    Book("Introduction to Algorithms", "Thomas H. Cormen, et al.", "9780262033848", 2009, 2, "Computer Science", "Comprehensive textbook on algorithms."),
    Book("Clean Code", "Robert C. Martin", "9780132350884", 2008, 4, "Programming", "Principles and best practices for writing clean code."),
    Book("The Alchemist", "Paulo Coelho", "9780061122415", 1988, 5, "Philosophy", "A fable about following your dream."),
    Book("Principles of Economics", "N. Gregory Mankiw", "9781133583231", 2014, 2, "Economics", "Introductory textbook covering economics."),
]


# ---------- CLI helpers ----------
def pretty_book(b: Book) -> str:
    return f"{b.title} — {b.author} (ISBN: {b.isbn}, Year: {b.year}) | Category: {b.category} | Copies: {b.copies}\n    {b.description}"


def input_int(prompt: str, default: Optional[int] = None) -> int:
    while True:
        try:
            s = input(prompt).strip()
            if s == "" and default is not None:
                return default
            return int(s)
        except ValueError:
            print("Please enter a valid integer.")


def pause():
    input("\nPress Enter to continue...")


# ---------- Main Program (CLI) ----------
def main():
    lib = Library()
    lib.load()

    if not lib.books:
        for b in SAMPLE_BOOKS:
            lib.add_book(b)
        lib.save()

    while True:
        os.system('cls' if os.name == 'nt' else 'clear')
        print("""
=== Library Management System ===
1. List all books
2. Search books
3. Add a new book
4. Remove a book
5. Register member
6. Borrow book
7. Return book
8. Member details & history
9. Overdue books report
10. Save data
0. Exit
""")
        choice = input("Select an option: ").strip()

        if choice == "1":
            print("\nBooks in library:\n")
            for b in lib.list_books():
                print(pretty_book(b))
            pause()

        elif choice == "2":
            q = input("Enter search query: ").strip()
            print("Search by [any/title/author/isbn/category], default any")
            field = input("Field: ").strip().lower() or "any"
            found = lib.search_books(q, field)
            print(f"\nFound {len(found)} result(s):\n")
            for b in found:
                print(pretty_book(b))
            pause()

        elif choice == "3":
            print("\nAdd new book")
            title = input("Title: ").strip()
            author = input("Author: ").strip()
            isbn = input("ISBN: ").strip()
            year = input_int("Year: ")
            copies = input_int("Copies: ")
            category = input("Category: ").strip()
            description = input("Short description: ").strip()
            b = Book(title, author, isbn, year, copies, category, description)
            lib.add_book(b)
            lib.save()
            print("Book added.")
            pause()

        elif choice == "4":
            id_or_isbn = input("Enter Book ID or ISBN to remove: ").strip()
            target = next((b.id for b in lib.books.values() if b.isbn == id_or_isbn or b.id == id_or_isbn), None)
            if target and lib.remove_book(target):
                lib.save()
                print("Book removed.")
            else:
                print("Book not found.")
            pause()

        elif choice == "5":
            print("\nRegister new member")
            name = input("Name: ").strip()
            email = input("Email: ").strip()
            existing = lib.find_member_by_email(email)
            if existing:
                print("Member with this email already exists:")
                print(existing.to_dict())
            else:
                m = Member(name, email)
                lib.register_member(m)
                lib.save()
                print(f"Member registered. Member ID: {m.id}")
            pause()

        elif choice == "6":
            print("\nBorrow Book")
            email = input("Member email: ").strip()
            member = lib.find_member_by_email(email)
            if not member:
                print("Member not found. Register first.")
                pause()
                continue
            id_or_isbn = input("Enter Book ID or ISBN to borrow: ").strip()
            book = next((b for b in lib.books.values() if b.isbn == id_or_isbn or b.id == id_or_isbn), None)
            if not book:
                print("Book not found.")
                pause()
                continue
            days = input_int("Borrow for how many days? [default 14]: ", default=14)
            ok = lib.borrow_book(member.id, book.id, days)
            if ok:
                lib.save()
                print(f"Book borrowed. Due date: {(datetime.date.today() + datetime.timedelta(days=days)).isoformat()}")
            else:
                print("Could not borrow book (maybe no copies available).")
            pause()

        elif choice == "7":
            print("\nReturn Book")
            email = input("Member email: ").strip()
            member = lib.find_member_by_email(email)
            if not member:
                print("Member not found.")
                pause()
                continue
            id_or_isbn = input("Enter Book ID or ISBN to return: ").strip()
            book = next((b for b in lib.books.values() if b.isbn == id_or_isbn or b.id == id_or_isbn), None)
            if not book:
                print("Book not found.")
                pause()
                continue
            res = lib.return_book(member.id, book.id)
            if res.get("success"):
                lib.save()
                if res.get("fine", 0) > 0:
                    print(f"Book returned. Late by {res['late_days']} day(s). Fine: {res['fine']}")
                else:
                    print("Book returned on time. Thank you!")
            else:
                print("Return failed:", res.get("error"))
            pause()

        elif choice == "8":
            email = input("Member email: ").strip()
            member = lib.find_member_by_email(email)
            if not member:
                print("Member not found.")
                pause()
                continue
            print("\nMember details:")
            print(json.dumps(member.to_dict(), indent=2))
            print("\nHistory:")
            for h in lib.member_history(member.id):
                print(h)
            pause()

        elif choice == "9":
            print("\nOverdue books:\n")
            overdue = lib.overdue_books()
            if not overdue:
                print("No overdue books.")
            for item in overdue:
                m = item["member"]
                r = item["record"]
                b = lib.books.get(r["book_id"]) if r else None
                print(f"Member: {m.name} ({m.email}) | Book: {b.title if b else r['book_id']} | Due: {r['due_date']} | Days overdue: {item['days_overdue']}")
            pause()

        elif choice == "10":
            lib.save()
            print("Data saved to disk.")
            pause()

        elif choice == "0":
            print("Saving data and exiting...")
            lib.save()
            break

        else:
            print("Invalid choice. Try again.")
            pause()


if __name__ == "__main__":
    main()
