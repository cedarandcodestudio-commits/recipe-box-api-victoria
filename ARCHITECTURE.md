\# Architecture



\## Service boundaries



\- The users service owns all users data (emails, password hashes) and must not read or write recipe tables.

\- The recipes service owns all recipes data (title, ingredients, instructions, owner\_id) and must not read or write user tables.

\- The gateway owns no data. It only forwards HTTP requests and must not connect to any database.

\- If a service needs another service's data, it must ask through that service's API.



\## Ownership



\- Removed `FOREIGN KEY(owner\_id) REFERENCES users(id)` from the recipes table, keeping existing data.

\- Ownership is enforced by comparing `owner\_id` to the verified JWT `sub` claim. A mismatch returns 403.

\- Services don't read each other's tables, and `Recipe` has no `User` relationship.

