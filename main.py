"""Start SongShuffler and require login before opening the menu."""

from getpass import getpass

from auth import Login, LoginResult
from console import Console


def authenticate(login: Login) -> bool:
    """Prompt for credentials and keep the menu hidden until login succeeds."""
    while True:
        remaining = login.seconds_until_retry()
        if remaining:
            # Do not ask for credentials while the countdown is active.
            print(f"Login locked. {remaining} seconds remaining.")
            if input("Press Enter to check again, or Q to quit: ").strip().casefold() == "q":
                return False
            continue

        result = login.attempt(input("Username: "), getpass("Password: "))
        if result is LoginResult.ACCEPTED:
            return True
        if result is LoginResult.LOCKED:
            print("Three failed attempts. Login locked for five minutes.")
        else:
            print("Incorrect username or password. Try again.")


def main() -> None:
    """Run the menu only after login and handle a closed or interrupted console."""
    print("SongShuffler")
    try:
        if authenticate(Login()):
            Console().run()
    except (EOFError, KeyboardInterrupt):
        print()
    print("Goodbye.")


# Importing this file in a test should not start the interactive app.
if __name__ == "__main__":
    main()
