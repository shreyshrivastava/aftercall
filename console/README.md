# AfterCall staff website

Practice staff use this Next.js site to see calls and pick up handovers.

Start it from the project folder with `make console`, and test it with `make console-check`. Read [DESIGN.md](DESIGN.md) before you change how it looks.

It needs two settings, and `make console` fills in both:

- `API_URL`: where AfterCall is running, normally http://localhost:8000
- `CONSOLE_TOKEN`: the staff token, which must match the one AfterCall uses
