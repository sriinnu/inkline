CREATE TABLE authors (id INTEGER PRIMARY KEY AUTOINCREMENT, name);
CREATE TABLE books (id INTEGER PRIMARY KEY, author_id, title, FOREIGN KEY (author_id) REFERENCES authors(id));
CREATE TABLE "reviews" (id, book_id, body);
PRAGMA foreign_keys = ON;
