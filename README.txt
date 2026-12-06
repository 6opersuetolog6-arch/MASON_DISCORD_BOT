MASON / SEVEROV FAMILY DISCORD BOT
Developer: MASON

INSTALLATION (Windows)
1. Install Python 3.11 or newer.
2. Open this folder in VS Code.
3. Open Terminal and run:
   py -m venv .venv
   .venv\Scripts\activate
   py -m pip install -r requirements.txt
4. Rename .env.example to .env and insert the bot token and server ID.
5. In Discord Developer Portal, enable SERVER MEMBERS INTENT if your existing bot features require it.
6. Invite the bot with the required permissions and run:
   py main.py

IMPORTANT ABOUT /УДАЛИТЬ
- The command is intentionally restricted to server administrators.
- The confirmation button works only for the administrator who invoked the command.
- It deletes channels/categories and ordinary roles the bot can manage, then creates public text channels.
- @everyone, managed integration roles, and roles at/above the bot's highest role are preserved.
- Discord permission hierarchy and API limits still apply. The completion message reports the actual number created and any errors.
- Test on a disposable server first. This operation is destructive and cannot be automatically undone.

The bot's existing database file is created automatically on first run. Keep backups of severov.sqlite3.
