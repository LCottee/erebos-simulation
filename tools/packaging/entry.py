"""Entry script that PyInstaller builds into the packaged backend executable; it starts the server."""

from backend.hidden_agenda.main import main

if __name__ == "__main__":
    main()

