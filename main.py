"""SEVEROV FAMILY DISCORD BOT | Developer: MASON"""

import os
import re
import sqlite3
import random
import asyncio
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
_raw_guild_id = os.getenv("GUILD_ID", "").strip()
GUILD_ID = int(_raw_guild_id) if _raw_guild_id.isdigit() else None

# ------------------------------ ID НАСТРОЙКИ ------------------------------
WELCOME_CHANNEL_ID = 1578710553885417552
RECRUITMENT_CHANNEL_ID = 1578488546732417215
APPLICATION_CATEGORY_ID = 1578730760779730965
APPLICATION_LOG_CHANNEL_ID = 1578488711459373136
AFK_CHANNEL_ID = 1578488584489668618
SENIOR_CHANNEL_ID = 1578488594824171654
PROMOTION_CHANNEL_ID = 1578488624935084182
REPRIMAND_CHANNEL_ID = 1578488634674389086

LEADER_ROLE_ID = 1578488421419061358
DEPUTY_ROLE_ID = 1578488427043749960
HIGH_RANK_ROLE_ID = 1578488430625820682
RECRUIT_ROLE_ID = 1578488437336707184
MAIN_ROLE_ID = 1578488440578773084
ONLY_CAPT_ROLE_ID = 1578488443774697623
YOUNG_ROLE_ID = 1578488456231919727
MEMBER_ROLE_ID = 1578488473457918032

STAFF_ROLE_IDS = {LEADER_ROLE_ID, DEPUTY_ROLE_ID, HIGH_RANK_ROLE_ID, RECRUIT_ROLE_ID}
MP_ROLE_IDS = {LEADER_ROLE_ID, DEPUTY_ROLE_ID, HIGH_RANK_ROLE_ID}
SENIOR_ROLE_IDS = {LEADER_ROLE_ID, DEPUTY_ROLE_ID, HIGH_RANK_ROLE_ID}
PROMOTION_REVIEW_ROLE_IDS = {LEADER_ROLE_ID, DEPUTY_ROLE_ID, HIGH_RANK_ROLE_ID}
REPRIMAND_REVIEW_ROLE_IDS = {LEADER_ROLE_ID, DEPUTY_ROLE_ID}

# 1-й и 2-й ранги не имеют отдельной роли. 3-6 ранги сопоставлены ролям семьи.
RANK_ROLE_IDS = {
    1: None,
    2: None,
    3: YOUNG_ROLE_ID,
    4: ONLY_CAPT_ROLE_ID,
    5: MAIN_ROLE_ID,
    6: RECRUIT_ROLE_ID,
}
RANK_ROLE_SET = {x for x in RANK_ROLE_IDS.values() if x}

DB_PATH = "severov.sqlite3"
COLOR = discord.Color.from_rgb(48, 190, 180)
ALLOWED_MENTIONS = discord.AllowedMentions(users=True, roles=True, everyone=False)

WELCOME_MESSAGES = [
    "Добро пожаловать в **Severov**! Осваивайся, знакомься с семьёй и уважай тех, кто рядом.",
    "Новый человек в **Severov**. Рады видеть тебя среди нас. Пусть пребывание в семье будет долгим и достойным.",
    "Сервер пополнился. Добро пожаловать в **Severov**! Изучи каналы и знакомься с участниками.",
    "Приветствуем тебя в **Severov**. Здесь ценят команду, уважение и общее дело.",
    "Добро пожаловать в семью **Severov**! Хорошего онлайна и приятного общения.",
    "В **Severov** прибыл новый участник. Рады знакомству, располагайся!",
]

intents = discord.Intents.default()
intents.guilds = True
intents.members = True
bot = commands.Bot(command_prefix=None, intents=intents)


# -------------------------------- БАЗА ДАННЫХ ------------------------------
def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with db() as con:
        con.execute("CREATE TABLE IF NOT EXISTS counters (name TEXT PRIMARY KEY, value INTEGER NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS afk (user_id INTEGER PRIMARY KEY, reason TEXT NOT NULL, since TEXT NOT NULL)")
        con.execute("""CREATE TABLE IF NOT EXISTS applications (
            channel_id INTEGER PRIMARY KEY, app_no INTEGER NOT NULL, user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open')""")
        con.execute("""CREATE TABLE IF NOT EXISTS events (
            event_id INTEGER PRIMARY KEY, guild_id INTEGER NOT NULL, channel_id INTEGER NOT NULL,
            message_id INTEGER, name TEXT NOT NULL, event_time TEXT NOT NULL, slots INTEGER NOT NULL,
            creator_id INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'open')""")
        con.execute("""CREATE TABLE IF NOT EXISTS event_attendees (
            event_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
            PRIMARY KEY(event_id, user_id))""")
        con.execute("""CREATE TABLE IF NOT EXISTS mp_participation (
            guild_id INTEGER NOT NULL, event_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
            event_name TEXT NOT NULL, completed_at TEXT NOT NULL,
            PRIMARY KEY(guild_id, event_id, user_id))""")
        con.execute("""CREATE TABLE IF NOT EXISTS workflow_applications (
            channel_id INTEGER PRIMARY KEY, app_no INTEGER NOT NULL, kind TEXT NOT NULL,
            user_id INTEGER NOT NULL, created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open', payload TEXT)""")
        con.execute("""CREATE TABLE IF NOT EXISTS economy_balances (
            guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL, balance INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(guild_id, user_id))""")
        con.execute("""CREATE TABLE IF NOT EXISTS mentorships (
            guild_id INTEGER NOT NULL, newcomer_id INTEGER NOT NULL, mentor_id INTEGER NOT NULL,
            assigned_at TEXT NOT NULL, PRIMARY KEY(guild_id, newcomer_id))""")


def next_number(name: str) -> int:
    with db() as con:
        row = con.execute("SELECT value FROM counters WHERE name=?", (name,)).fetchone()
        number = (row["value"] if row else 0) + 1
        con.execute("INSERT OR REPLACE INTO counters(name,value) VALUES(?,?)", (name, number))
        return number


# -------------------------------- ОБЩИЕ ФУНКЦИИ ----------------------------
def base_embed(title: str, description: str = "") -> discord.Embed:
    embed = discord.Embed(title=title, description=description, color=COLOR, timestamp=datetime.now(timezone.utc))
    embed.set_footer(text="SEVEROV FAMILY • DEVELOPER: MASON")
    return embed


def has_any_role(member: discord.Member, role_ids: set[int]) -> bool:
    return any(role.id in role_ids for role in member.roles)


def allowed(interaction: discord.Interaction, role_ids: set[int]) -> bool:
    return isinstance(interaction.user, discord.Member) and has_any_role(interaction.user, role_ids)


def role_ping(role_id: int) -> str:
    return f"<@&{role_id}>"


async def safe_dm(user: discord.abc.User, embed: discord.Embed) -> bool:
    try:
        await user.send(embed=embed)
        return True
    except (discord.Forbidden, discord.HTTPException):
        return False


async def get_text_channel(guild: discord.Guild, channel_id: int):
    channel = guild.get_channel(channel_id)
    if isinstance(channel, discord.TextChannel):
        return channel
    try:
        channel = await guild.fetch_channel(channel_id)
        return channel if isinstance(channel, discord.TextChannel) else None
    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
        return None


async def get_application_category(guild: discord.Guild):
    category = guild.get_channel(APPLICATION_CATEGORY_ID)
    if isinstance(category, discord.CategoryChannel):
        return category
    try:
        category = await guild.fetch_channel(APPLICATION_CATEGORY_ID)
        return category if isinstance(category, discord.CategoryChannel) else None
    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
        return None


def private_channel_overwrites(guild: discord.Guild, applicant: discord.Member, reviewer_ids: set[int]):
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        applicant: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True,
                                                attach_files=True, embed_links=True),
    }
    if guild.me:
        overwrites[guild.me] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                            read_message_history=True, manage_channels=True,
                                                            manage_messages=True)
    for role_id in reviewer_ids:
        role = guild.get_role(role_id)
        if role:
            overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                             read_message_history=True, manage_channels=True)
    return overwrites


async def find_panel(channel: discord.TextChannel, title: str):
    async for message in channel.history(limit=75):
        if message.author == bot.user and message.embeds and message.embeds[0].title == title:
            return message
    return None


async def ensure_panel(guild: discord.Guild, channel_id: int, title: str,
                       embed: discord.Embed, view: discord.ui.View):
    channel = await get_text_channel(guild, channel_id)
    if not channel:
        print(f"[WARN] Не найден канал {channel_id} для панели «{title}»")
        return
    try:
        message = await find_panel(channel, title)
        if message:
            await message.edit(embed=embed, view=view)
        else:
            await channel.send(embed=embed, view=view)
    except discord.HTTPException as exc:
        print(f"[WARN] Не удалось опубликовать панель {title}: {exc}")


async def notify_log(guild: discord.Guild, embed: discord.Embed):
    channel = await get_text_channel(guild, APPLICATION_LOG_CHANNEL_ID)
    if channel:
        await channel.send(embed=embed)


# ------------------------------- ПРИЁМ В СЕМЬЮ -----------------------------
class FamilyApplicationModal(discord.ui.Modal, title="Заявка в семью Severov"):
    nickname = discord.ui.TextInput(label="Nick Name | Static ID", placeholder="Ваш Nick Name и Static ID", max_length=100)
    age = discord.ui.TextInput(label="Возраст IRL", placeholder="Сколько вам лет?", max_length=20)
    source = discord.ui.TextInput(label="Как узнали о семье?", placeholder="Откуда вы узнали о Severov?", max_length=300)
    families = discord.ui.TextInput(label="В каких семьях состояли?", placeholder="Предыдущие семьи или «Не состоял»", style=discord.TextStyle.paragraph, max_length=500)
    shooting = discord.ui.TextInput(label="Откат стрельбы (по желанию)", placeholder="Ссылка на откат или «Не имеется»", required=False, max_length=300)

    async def on_submit(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message("Подать заявку можно только на сервере.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        category = await get_application_category(interaction.guild)
        if not category:
            return await interaction.followup.send("Категория заявок не найдена. Проверьте ID и права бота.", ephemeral=True)

        app_no = next_number("family_application")
        try:
            channel = await interaction.guild.create_text_channel(
                name=f"заявка-{app_no:04d}", category=category,
                overwrites=private_channel_overwrites(interaction.guild, interaction.user, STAFF_ROLE_IDS),
                topic=f"Заявка в семью №{app_no} | user_id={interaction.user.id}")
        except discord.HTTPException as exc:
            return await interaction.followup.send(f"Не удалось создать канал заявки: {exc}", ephemeral=True)

        created = datetime.now(timezone.utc)
        with db() as con:
            con.execute("INSERT INTO applications(channel_id,app_no,user_id,created_at,status) VALUES(?,?,?,?, 'open')",
                        (channel.id, app_no, interaction.user.id, created.isoformat()))
        embed = base_embed(f"ЗАЯВКА В СЕМЬЮ №{app_no:04d}", "Новая анкета кандидата в семью **Severov**.")
        embed.add_field(name="Время подачи", value=discord.utils.format_dt(created, style="F"), inline=False)
        embed.add_field(name="Кандидат", value=f"{interaction.user.mention}\n`{interaction.user.id}`", inline=True)
        embed.add_field(name="Nick Name | Static ID", value=self.nickname.value, inline=False)
        embed.add_field(name="Возраст IRL", value=self.age.value, inline=True)
        embed.add_field(name="Как узнал о семье", value=self.source.value, inline=False)
        embed.add_field(name="Предыдущие семьи", value=self.families.value, inline=False)
        embed.add_field(name="Откат стрельбы", value=self.shooting.value or "Не указан", inline=False)
        await channel.send(content=" ".join(role_ping(x) for x in STAFF_ROLE_IDS), embed=embed,
                           view=FamilyReviewView(app_no, interaction.user.id), allowed_mentions=ALLOWED_MENTIONS)
        await interaction.followup.send(f"Заявка **№{app_no:04d}** отправлена: {channel.mention}.", ephemeral=True)


class RecruitmentView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Подать заявку в семью", style=discord.ButtonStyle.success,
                       emoji="📩", custom_id="severov:family:apply")
    async def apply(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FamilyApplicationModal())


class VoiceChannelSelect(discord.ui.ChannelSelect):
    def __init__(self, app_no: int, user_id: int):
        super().__init__(placeholder="Выберите голосовой канал для обзвона",
                         channel_types=[discord.ChannelType.voice, discord.ChannelType.stage_voice],
                         min_values=1, max_values=1)
        self.app_no = app_no
        self.user_id = user_id

    async def callback(self, interaction: discord.Interaction):
        if not allowed(interaction, STAFF_ROLE_IDS):
            return await interaction.response.send_message("У вас нет доступа к заявкам.", ephemeral=True)
        voice = self.values[0]
        member = interaction.guild.get_member(self.user_id)
        if member is None:
            try:
                member = await interaction.guild.fetch_member(self.user_id)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                member = None
        if member:
            dm = base_embed("SEVEROV | Приглашение на обзвон",
                            f"Ваша заявка **№{self.app_no:04d}** рассматривается.\n\n"
                            f"Вас приглашают на голосовой обзвон в канал **{voice.name}**.\n"
                            f"Подключитесь: {voice.mention}")
            sent = await safe_dm(member, dm)
            status = "ЛС отправлено." if sent else "Не удалось отправить ЛС: возможно, у пользователя закрыты сообщения."
        else:
            status = "Пользователь не найден на сервере."
        await interaction.response.send_message(f"{status} Канал: {voice.mention}", ephemeral=True)


class VoiceSelectView(discord.ui.View):
    def __init__(self, app_no: int, user_id: int):
        super().__init__(timeout=180)
        self.add_item(VoiceChannelSelect(app_no, user_id))


class FamilyRejectModal(discord.ui.Modal, title="Причина отказа"):
    reason = discord.ui.TextInput(label="Причина отказа", placeholder="Обязательно укажите причину",
                                  style=discord.TextStyle.paragraph, min_length=3, max_length=700)

    def __init__(self, app_no: int, user_id: int):
        super().__init__()
        self.app_no, self.user_id = app_no, user_id

    async def on_submit(self, interaction: discord.Interaction):
        if not allowed(interaction, STAFF_ROLE_IDS):
            return await interaction.response.send_message("Нет доступа.", ephemeral=True)
        await finish_family_application(interaction, self.app_no, self.user_id, False, self.reason.value)


class FamilyReviewView(discord.ui.View):
    def __init__(self, app_no: int, user_id: int):
        super().__init__(timeout=None)
        self.app_no, self.user_id = app_no, user_id
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                action = "call" if item.label == "Пригласить на обзвон" else ("approve" if item.label == "Одобрить заявку" else "reject")
                item.custom_id = f"severov:family:{action}:{app_no}:{user_id}"

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not allowed(interaction, STAFF_ROLE_IDS):
            await interaction.response.send_message("Эти кнопки доступны только уполномоченным ролям.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Пригласить на обзвон", style=discord.ButtonStyle.primary, emoji="🎙️", custom_id="severov:family:call")
    async def call(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Выберите голосовой канал:", view=VoiceSelectView(self.app_no, self.user_id), ephemeral=True)

    @discord.ui.button(label="Одобрить заявку", style=discord.ButtonStyle.success, emoji="✅", custom_id="severov:family:approve")
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        await finish_family_application(interaction, self.app_no, self.user_id, True)

    @discord.ui.button(label="Отклонить заявку", style=discord.ButtonStyle.danger, emoji="❌", custom_id="severov:family:reject")
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FamilyRejectModal(self.app_no, self.user_id))


async def assign_mentor(guild: discord.Guild, newcomer: discord.Member):
    """Assign the least-loaded available senior member; High Rank is preferred."""
    with db() as con:
        existing = con.execute(
            "SELECT mentor_id FROM mentorships WHERE guild_id=? AND newcomer_id=?",
            (guild.id, newcomer.id),
        ).fetchone()
        if existing:
            return guild.get_member(int(existing["mentor_id"]))

        candidates = []
        for role_id in (HIGH_RANK_ROLE_ID, DEPUTY_ROLE_ID, LEADER_ROLE_ID):
            candidates = [m for m in guild.members if not m.bot and m.id != newcomer.id
                          and any(r.id == role_id for r in m.roles)]
            if candidates:
                break
        if not candidates:
            return None

        loads = {}
        for member in candidates:
            row = con.execute(
                "SELECT COUNT(*) AS n FROM mentorships WHERE guild_id=? AND mentor_id=?",
                (guild.id, member.id),
            ).fetchone()
            loads[member.id] = int(row["n"])
        candidates.sort(key=lambda m: (loads[m.id], m.display_name.casefold(), m.id))
        mentor = candidates[0]
        con.execute(
            "INSERT OR REPLACE INTO mentorships(guild_id,newcomer_id,mentor_id,assigned_at) VALUES(?,?,?,?)",
            (guild.id, newcomer.id, mentor.id, datetime.now(timezone.utc).isoformat()),
        )
        return mentor


async def notify_mentor_pair(newcomer: discord.Member, mentor: discord.Member):
    await safe_dm(newcomer, base_embed(
        "SEVEROV | Ваш наставник назначен",
        f"Ваш наставник: {mentor.mention} ({discord.utils.escape_markdown(mentor.display_name)}).\n"
        "Он поможет освоиться в семье и разобраться с внутренними правилами."
    ))
    await safe_dm(mentor, base_embed(
        "SEVEROV | Вам назначен новичок",
        f"Ваш подопечный: {newcomer.mention} ({discord.utils.escape_markdown(newcomer.display_name)}).\n"
        "Помогите участнику освоиться в семье."
    ))


async def finish_family_application(interaction: discord.Interaction, app_no: int, user_id: int,
                                    approved: bool, reason: str = ""):
    guild, channel = interaction.guild, interaction.channel
    if not guild or not isinstance(channel, discord.TextChannel):
        return await interaction.response.send_message("Не удалось определить канал заявки.", ephemeral=True)
    with db() as con:
        row = con.execute("SELECT * FROM applications WHERE channel_id=? AND status='open'", (channel.id,)).fetchone()
        if not row:
            return await interaction.response.send_message("Заявка уже закрыта или не найдена.", ephemeral=True)
        con.execute("UPDATE applications SET status=? WHERE channel_id=?", ("approved" if approved else "rejected", channel.id))

    applicant = guild.get_member(user_id)
    if applicant is None:
        try:
            applicant = await guild.fetch_member(user_id)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            applicant = None
    role_error = None
    if approved and applicant:
        role = guild.get_role(MEMBER_ROLE_ID)
        if role:
            try:
                await applicant.add_roles(role, reason=f"Одобрена заявка Severov №{app_no:04d}")
            except (discord.Forbidden, discord.HTTPException) as exc:
                role_error = str(exc)
        else:
            role_error = f"Роль участника {MEMBER_ROLE_ID} не найдена."
        if not role_error:
            mentor = await assign_mentor(guild, applicant)
            if mentor:
                await notify_mentor_pair(applicant, mentor)

    if applicant:
        if approved:
            dm = base_embed("SEVEROV | Заявка одобрена", f"Поздравляем! Ваша заявка **№{app_no:04d}** одобрена.\nДобро пожаловать в семью **Severov**!")
        else:
            dm = base_embed("SEVEROV | Заявка отклонена", f"Ваша заявка **№{app_no:04d}** отклонена.\n\n**Причина:** {reason}")
        await safe_dm(applicant, dm)

    log = base_embed(f"Заявка в семью №{app_no:04d} | {'Одобрена' if approved else 'Отклонена'}")
    log.add_field(name="Пользователь", value=f"<@{user_id}>\n`{user_id}`", inline=True)
    log.add_field(name="Рассмотрел", value=interaction.user.mention, inline=True)
    log.add_field(name="Результат", value="Одобрена" if approved else "Отклонена", inline=True)
    if reason:
        log.add_field(name="Причина", value=reason, inline=False)
    if role_error:
        log.add_field(name="Ошибка выдачи роли", value=role_error[:900], inline=False)
    await notify_log(guild, log)

    await interaction.response.send_message(f"Заявка №{app_no:04d} {'одобрена' if approved else 'отклонена'}. Канал будет удалён.", ephemeral=True)
    await asyncio.sleep(2)
    try:
        await channel.delete(reason=f"Заявка Severov №{app_no:04d} закрыта")
    except discord.HTTPException:
        pass


# -------------------------------- МЕРОПРИЯТИЯ /МП --------------------------
def get_event(event_id: int):
    with db() as con:
        return con.execute("SELECT * FROM events WHERE event_id=?", (event_id,)).fetchone()


def get_event_attendees(event_id: int):
    with db() as con:
        return [r["user_id"] for r in con.execute("SELECT user_id FROM event_attendees WHERE event_id=? ORDER BY user_id", (event_id,)).fetchall()]


def make_event_embed(row):
    attendees = get_event_attendees(row["event_id"])
    embed = base_embed(f"📣 МЕРОПРИЯТИЕ | {row['name']}")
    embed.add_field(name="🕒 Время мероприятия", value=row["event_time"], inline=True)
    embed.add_field(name="🎟️ Места", value=f"{max(0, row['slots'] - len(attendees))} свободно из {row['slots']}", inline=True)
    embed.add_field(name="Организатор", value=f"<@{row['creator_id']}>", inline=True)
    attendee_text = "\n".join(f"• <@{uid}>" for uid in attendees) if attendees else "Пока никто не записался."
    embed.add_field(name=f"Участники ({len(attendees)}/{row['slots']})", value=attendee_text[:1024], inline=False)
    status_text = {"open": "🟢 Набор открыт", "closed": "🔒 Запись закрыта, ожидает фиксации итогов", "completed": "✅ МП завершено, участие зафиксировано"}
    embed.add_field(name="Статус", value=status_text.get(row["status"], row["status"]), inline=False)
    embed.set_footer(text=f"SEVEROV FAMILY • Мероприятие №{row['event_id']:04d} • DEVELOPER: MASON")
    return embed


class MPEventView(discord.ui.View):
    def __init__(self, event_id: int, status: str = "open"):
        super().__init__(timeout=None)
        self.event_id = event_id
        join = discord.ui.Button(label="Присоединиться", style=discord.ButtonStyle.success, emoji="➕",
                                 custom_id=f"severov:mp:join:{event_id}", disabled=status != "open")
        finish = discord.ui.Button(label="Закрыть запись", style=discord.ButtonStyle.danger, emoji="🔒",
                                   custom_id=f"severov:mp:finish:{event_id}", disabled=status != "open")
        complete = discord.ui.Button(label="Зафиксировать итоги", style=discord.ButtonStyle.primary, emoji="✅",
                                     custom_id=f"severov:mp:complete:{event_id}", disabled=status != "closed")
        join.callback = self.join_event
        finish.callback = self.finish_event
        complete.callback = self.complete_event
        self.add_item(join)
        self.add_item(finish)
        self.add_item(complete)

    async def join_event(self, interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message("Мероприятие доступно только на сервере.", ephemeral=True)
        if not isinstance(interaction.user, discord.Member) or not has_any_role(interaction.user, {MEMBER_ROLE_ID}):
            return await interaction.response.send_message("Записываться могут только участники семьи.", ephemeral=True)
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute("SELECT * FROM events WHERE event_id=? AND guild_id=?", (self.event_id, interaction.guild.id)).fetchone()
            if not row or row["status"] != "open":
                con.rollback()
                return await interaction.response.send_message("Запись на мероприятие закрыта.", ephemeral=True)
            current = con.execute("SELECT 1 FROM event_attendees WHERE event_id=? AND user_id=?", (self.event_id, interaction.user.id)).fetchone()
            if current:
                con.execute("DELETE FROM event_attendees WHERE event_id=? AND user_id=?", (self.event_id, interaction.user.id))
                result = "Вы удалены из списка участников."
            else:
                count = con.execute("SELECT COUNT(*) AS n FROM event_attendees WHERE event_id=?", (self.event_id,)).fetchone()["n"]
                if count >= row["slots"]:
                    con.rollback()
                    return await interaction.response.send_message("Свободных мест больше нет.", ephemeral=True)
                con.execute("INSERT INTO event_attendees(event_id,user_id) VALUES(?,?)", (self.event_id, interaction.user.id))
                result = "Вы добавлены в список участников."
        await interaction.response.edit_message(embed=make_event_embed(get_event(self.event_id)), view=MPEventView(self.event_id))
        await interaction.followup.send(result, ephemeral=True)

    async def finish_event(self, interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message("Мероприятие доступно только на сервере.", ephemeral=True)
        row = get_event(self.event_id)
        if not row or row["guild_id"] != interaction.guild.id:
            return await interaction.response.send_message("Мероприятие не найдено.", ephemeral=True)
        if row["creator_id"] != interaction.user.id:
            return await interaction.response.send_message("Закрыть запись может только создатель мероприятия.", ephemeral=True)
        if row["status"] != "open":
            return await interaction.response.send_message("Запись уже закрыта.", ephemeral=True)
        with db() as con:
            con.execute("UPDATE events SET status='closed' WHERE event_id=? AND guild_id=? AND creator_id=? AND status='open'", (self.event_id, interaction.guild.id, interaction.user.id))
        await interaction.response.edit_message(embed=make_event_embed(get_event(self.event_id)), view=MPEventView(self.event_id, "closed"))
        await interaction.followup.send("Запись закрыта. После проведения МП нажмите «Зафиксировать итоги», чтобы добавить участников в статистику активности.", ephemeral=True)

    async def complete_event(self, interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message("Мероприятие доступно только на сервере.", ephemeral=True)
        row = get_event(self.event_id)
        if not row or row["guild_id"] != interaction.guild.id:
            return await interaction.response.send_message("Мероприятие не найдено.", ephemeral=True)
        if row["creator_id"] != interaction.user.id:
            return await interaction.response.send_message("Итоги может зафиксировать только создатель мероприятия.", ephemeral=True)
        if row["status"] != "closed":
            return await interaction.response.send_message("Сначала закройте запись на МП.", ephemeral=True)
        attendees = get_event_attendees(self.event_id)
        completed_at = datetime.now(timezone.utc).isoformat()
        with db() as con:
            for user_id in attendees:
                con.execute("INSERT OR IGNORE INTO mp_participation(guild_id,event_id,user_id,event_name,completed_at) VALUES(?,?,?,?,?)",
                            (interaction.guild.id, self.event_id, user_id, row["name"], completed_at))
            con.execute("UPDATE events SET status='completed' WHERE event_id=? AND guild_id=?", (self.event_id, interaction.guild.id))
        await interaction.response.edit_message(embed=make_event_embed(get_event(self.event_id)), view=MPEventView(self.event_id, "completed"))
        await interaction.followup.send(f"Итоги зафиксированы. В статистику активности добавлено участников: **{len(attendees)}**. Проверьте список перед фиксацией: записанные автоматически считаются участниками МП.", ephemeral=True)


class MPModal(discord.ui.Modal, title="Создание мероприятия Severov"):
    event_name = discord.ui.TextInput(label="Название мероприятия", placeholder="Например: Семейный сбор", max_length=100)
    event_time = discord.ui.TextInput(label="Время мероприятия", placeholder="Например: сегодня в 20:00 МСК", max_length=100)
    slots = discord.ui.TextInput(label="Количество мест", placeholder="Число от 1 до 500", max_length=3)

    async def on_submit(self, interaction: discord.Interaction):
        if not allowed(interaction, MP_ROLE_IDS):
            return await interaction.response.send_message("Команда доступна только Leader, Deputy Leader и High Rank.", ephemeral=True)
        if not interaction.guild or not interaction.channel:
            return await interaction.response.send_message("Команда работает только на сервере.", ephemeral=True)
        try:
            slots = int(self.slots.value.strip())
            if not 1 <= slots <= 500:
                raise ValueError
        except ValueError:
            return await interaction.response.send_message("Количество мест должно быть числом от 1 до 500.", ephemeral=True)

        await interaction.response.defer(ephemeral=True, thinking=True)
        event_id = next_number("event")
        with db() as con:
            con.execute("""INSERT INTO events(event_id,guild_id,channel_id,message_id,name,event_time,slots,creator_id,status)
                           VALUES(?,?,?,?,?,?,?,?, 'open')""",
                        (event_id, interaction.guild.id, interaction.channel.id, None,
                         self.event_name.value.strip(), self.event_time.value.strip(), slots, interaction.user.id))
        row = get_event(event_id)
        try:
            message = await interaction.channel.send(content=role_ping(MEMBER_ROLE_ID), embed=make_event_embed(row),
                                                     view=MPEventView(event_id), allowed_mentions=ALLOWED_MENTIONS)
        except discord.HTTPException as exc:
            with db() as con:
                con.execute("DELETE FROM events WHERE event_id=?", (event_id,))
            return await interaction.followup.send(f"Не удалось опубликовать мероприятие: {exc}", ephemeral=True)
        with db() as con:
            con.execute("UPDATE events SET message_id=? WHERE event_id=?", (message.id, event_id))
        await interaction.followup.send(f"Мероприятие **№{event_id:04d}** опубликовано: {message.jump_url}", ephemeral=True)


# -------------------------------- ПОВЫШЕНИЯ -------------------------------
def promotion_criteria(rank: int) -> str:
    rules = {
        1: "• Сменить фамилию персонажа на **Severov**.",
        2: "• Отыграть **2 МП**.\n• Отыграть **4 арены**: 2 спешик / 2 сайга.",
        3: "• Отыграть **5 МП**.\n• Отыграть **6 арен**: 3 спешик / 3 сайга.",
        4: "• Критерии следующего ранга не были указаны в исходных правилах. Приложите отчёт, решение принимает старший состав.",
        5: "• Позвать в семью **3 человек**, которых обзвонят действующие Recruit.\n• Пройти обзвон и получить одобрение Leader, Deputy Leader и High Rank.",
    }
    return rules.get(rank, "Критерии не указаны.")


def promotion_panel_embed():
    embed = base_embed("SEVEROV | Система повышений",
                       "Отчёты на повышение подаются через кнопку ниже. Доказательства выполненной работы обязательны.")
    embed.add_field(name="1 → 2 ранг", value=promotion_criteria(1), inline=False)
    embed.add_field(name="2 → 3 ранг", value=promotion_criteria(2), inline=False)
    embed.add_field(name="3 → 4 ранг", value=promotion_criteria(3), inline=False)
    embed.add_field(name="4 → 5 ранг", value=promotion_criteria(4), inline=False)
    embed.add_field(name="5 → Recruit", value=promotion_criteria(5), inline=False)
    embed.add_field(name="Порядок подачи", value="Нажмите **«Запрос на повышение»**, заполните форму и приложите ссылки на доказательства. Заявка создастся в приватном канале категории заявок.", inline=False)
    embed.set_footer(text="SEVEROV FAMILY • PROMOTION SYSTEM • DEVELOPER: MASON")
    return embed


class PromotionModal(discord.ui.Modal, title="Заявка на повышение"):
    nickname = discord.ui.TextInput(label="Nick Name", placeholder="Ваш игровой Nick Name", max_length=100)
    current_rank = discord.ui.TextInput(label="Ранг в семье", placeholder="Текущий ранг: 1, 2, 3, 4 или 5", max_length=20)
    family_time = discord.ui.TextInput(label="Сколько находитесь в семье?", placeholder="Например: 3 недели", max_length=100)
    proof = discord.ui.TextInput(label="Доказательства проделанной работы", placeholder="Ссылки на отчёт, скриншоты или видео", style=discord.TextStyle.paragraph, max_length=900)

    async def on_submit(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message("Заявка доступна только на сервере.", ephemeral=True)
        match = re.search(r"\d+", self.current_rank.value)
        if not match or int(match.group()) not in range(1, 6):
            return await interaction.response.send_message("Укажите текущий ранг числом от 1 до 5.", ephemeral=True)
        current_rank = int(match.group())
        await interaction.response.defer(ephemeral=True, thinking=True)
        category = await get_application_category(interaction.guild)
        if not category:
            return await interaction.followup.send("Категория заявок не найдена. Проверьте ID и права бота.", ephemeral=True)
        app_no = next_number("promotion_application")
        try:
            channel = await interaction.guild.create_text_channel(
                name=f"повышение-{app_no:04d}", category=category,
                overwrites=private_channel_overwrites(interaction.guild, interaction.user, PROMOTION_REVIEW_ROLE_IDS),
                topic=f"Заявка на повышение №{app_no} | user_id={interaction.user.id}")
        except discord.HTTPException as exc:
            return await interaction.followup.send(f"Не удалось создать канал заявки: {exc}", ephemeral=True)
        created = datetime.now(timezone.utc)
        payload = f"{current_rank}|{current_rank + 1}|{self.nickname.value}|{self.family_time.value}|{self.proof.value}"
        with db() as con:
            con.execute("INSERT INTO workflow_applications(channel_id,app_no,kind,user_id,created_at,status,payload) VALUES(?,?,?,?,?,'open',?)",
                        (channel.id, app_no, "promotion", interaction.user.id, created.isoformat(), payload))
        embed = base_embed(f"📈 ЗАЯВКА НА ПОВЫШЕНИЕ №{app_no:04d}", "Отчёт участника семьи **Severov**.")
        embed.add_field(name="Время подачи", value=discord.utils.format_dt(created, style="F"), inline=False)
        embed.add_field(name="Заявитель", value=f"{interaction.user.mention}\n`{interaction.user.id}`", inline=True)
        embed.add_field(name="Nick Name", value=self.nickname.value, inline=True)
        embed.add_field(name="Текущий ранг", value=str(current_rank), inline=True)
        embed.add_field(name="Запрашиваемый ранг", value=str(current_rank + 1), inline=True)
        embed.add_field(name="Время в семье", value=self.family_time.value, inline=True)
        embed.add_field(name="Критерии повышения", value=promotion_criteria(current_rank), inline=False)
        embed.add_field(name="Доказательства", value=self.proof.value, inline=False)
        await channel.send(content=" ".join(role_ping(x) for x in PROMOTION_REVIEW_ROLE_IDS), embed=embed,
                           view=WorkflowReviewView(app_no, interaction.user.id, "promotion"), allowed_mentions=ALLOWED_MENTIONS)
        await interaction.followup.send(f"Заявка на повышение **№{app_no:04d}** отправлена: {channel.mention}.", ephemeral=True)


class PromotionPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Запрос на повышение", style=discord.ButtonStyle.success,
                       emoji="📈", custom_id="severov:promotion:open")
    async def open_form(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(PromotionModal())


# -------------------------------- СНЯТИЕ ВЫГОВОРА -------------------------
def reprimand_panel_embed():
    embed = base_embed("SEVEROV | Система снятия выговора",
                       "Для снятия выговора необходимо выполнить **одно** из условий своего ранга и приложить два доказательства.")
    embed.add_field(name="Для 1 ранга", value="• 20.000 на баланс семьи\n• Отыграть 1 МП", inline=False)
    embed.add_field(name="Для 2 ранга", value="• 30.000 на баланс семьи\n• Отыграть 2 МП", inline=False)
    embed.add_field(name="Для [3] Young", value="• 50.000 на баланс семьи\n• Отыграть 3 МП", inline=False)
    embed.add_field(name="Для [5] Main", value="• 50.000 на баланс семьи\n• Отыграть 4 МП", inline=False)
    embed.add_field(name="Для [6] Recruit", value="• 150.000 на баланс семьи\n• Принять в семью 5 человек", inline=False)
    embed.add_field(name="Подача заявки", value="Нажмите кнопку ниже, укажите Nick Name и приложите **два доказательства** выполнения одного из условий.", inline=False)
    embed.set_footer(text="SEVEROV FAMILY • REPRIMAND REMOVAL • DEVELOPER: MASON")
    return embed


class ReprimandModal(discord.ui.Modal, title="Заявка на снятие выговора"):
    nickname = discord.ui.TextInput(label="Ваш Nick Name", placeholder="Игровой Nick Name", max_length=100)
    proof_one = discord.ui.TextInput(label="Первое доказательство", placeholder="Ссылка на скриншот, видео или отчёт", max_length=400)
    proof_two = discord.ui.TextInput(label="Второе доказательство", placeholder="Вторая ссылка или подтверждение", max_length=400)

    async def on_submit(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message("Заявка доступна только на сервере.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        category = await get_application_category(interaction.guild)
        if not category:
            return await interaction.followup.send("Категория заявок не найдена. Проверьте ID и права бота.", ephemeral=True)
        app_no = next_number("reprimand_application")
        try:
            channel = await interaction.guild.create_text_channel(
                name=f"выговор-{app_no:04d}", category=category,
                overwrites=private_channel_overwrites(interaction.guild, interaction.user, REPRIMAND_REVIEW_ROLE_IDS),
                topic=f"Заявка на снятие выговора №{app_no} | user_id={interaction.user.id}")
        except discord.HTTPException as exc:
            return await interaction.followup.send(f"Не удалось создать канал заявки: {exc}", ephemeral=True)
        created = datetime.now(timezone.utc)
        payload = f"{self.nickname.value}|{self.proof_one.value}|{self.proof_two.value}"
        with db() as con:
            con.execute("INSERT INTO workflow_applications(channel_id,app_no,kind,user_id,created_at,status,payload) VALUES(?,?,?,?,?,'open',?)",
                        (channel.id, app_no, "reprimand", interaction.user.id, created.isoformat(), payload))
        embed = base_embed(f"⚖️ ЗАЯВКА НА СНЯТИЕ ВЫГОВОРА №{app_no:04d}", "Участник подал отчёт на снятие выговора.")
        embed.add_field(name="Время подачи", value=discord.utils.format_dt(created, style="F"), inline=False)
        embed.add_field(name="Заявитель", value=f"{interaction.user.mention}\n`{interaction.user.id}`", inline=True)
        embed.add_field(name="Nick Name", value=self.nickname.value, inline=True)
        embed.add_field(name="Доказательство №1", value=self.proof_one.value, inline=False)
        embed.add_field(name="Доказательство №2", value=self.proof_two.value, inline=False)
        await channel.send(content=f"{role_ping(LEADER_ROLE_ID)} {role_ping(DEPUTY_ROLE_ID)}", embed=embed,
                           view=WorkflowReviewView(app_no, interaction.user.id, "reprimand"), allowed_mentions=ALLOWED_MENTIONS)
        await interaction.followup.send(f"Заявка на снятие выговора **№{app_no:04d}** отправлена: {channel.mention}.", ephemeral=True)


class ReprimandPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Подать заявку на снятие выговора", style=discord.ButtonStyle.primary,
                       emoji="⚖️", custom_id="severov:reprimand:open")
    async def open_form(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(ReprimandModal())


# ----------------------------- ОБРАБОТКА ЗАЯВОК ----------------------------
class WorkflowRejectModal(discord.ui.Modal, title="Причина отказа"):
    reason = discord.ui.TextInput(label="Причина отказа", placeholder="Обязательно укажите причину",
                                  style=discord.TextStyle.paragraph, min_length=3, max_length=700)

    def __init__(self, app_no: int, user_id: int, kind: str):
        super().__init__()
        self.app_no, self.user_id, self.kind = app_no, user_id, kind

    async def on_submit(self, interaction: discord.Interaction):
        roles = PROMOTION_REVIEW_ROLE_IDS if self.kind == "promotion" else REPRIMAND_REVIEW_ROLE_IDS
        if not allowed(interaction, roles):
            return await interaction.response.send_message("У вас нет прав рассматривать эту заявку.", ephemeral=True)
        await finish_workflow_application(interaction, self.app_no, self.user_id, self.kind, False, self.reason.value)


class WorkflowReviewView(discord.ui.View):
    def __init__(self, app_no: int, user_id: int, kind: str):
        super().__init__(timeout=None)
        self.app_no, self.user_id, self.kind = app_no, user_id, kind
        prefix = "promotion" if kind == "promotion" else "reprimand"
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                action = "approve" if item.label == "Одобрить" else "reject"
                item.custom_id = f"severov:{prefix}:{action}:{app_no}:{user_id}"

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        roles = PROMOTION_REVIEW_ROLE_IDS if self.kind == "promotion" else REPRIMAND_REVIEW_ROLE_IDS
        if not allowed(interaction, roles):
            await interaction.response.send_message("У вас нет прав рассматривать эту заявку.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Одобрить", style=discord.ButtonStyle.success, emoji="✅", custom_id="severov:workflow:approve")
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        await finish_workflow_application(interaction, self.app_no, self.user_id, self.kind, True)

    @discord.ui.button(label="Отказать", style=discord.ButtonStyle.danger, emoji="❌", custom_id="severov:workflow:reject")
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(WorkflowRejectModal(self.app_no, self.user_id, self.kind))


async def finish_workflow_application(interaction: discord.Interaction, app_no: int, user_id: int,
                                      kind: str, approved: bool, reason: str = ""):
    guild, channel = interaction.guild, interaction.channel
    if not guild or not isinstance(channel, discord.TextChannel):
        return await interaction.response.send_message("Не удалось определить канал заявки.", ephemeral=True)
    reviewer_roles = PROMOTION_REVIEW_ROLE_IDS if kind == "promotion" else REPRIMAND_REVIEW_ROLE_IDS
    if not allowed(interaction, reviewer_roles):
        return await interaction.response.send_message("Нет доступа.", ephemeral=True)
    with db() as con:
        row = con.execute("SELECT * FROM workflow_applications WHERE channel_id=? AND app_no=? AND kind=? AND status='open'",
                          (channel.id, app_no, kind)).fetchone()
        if not row:
            return await interaction.response.send_message("Заявка уже обработана или не найдена.", ephemeral=True)
        con.execute("UPDATE workflow_applications SET status=? WHERE channel_id=?",
                    ("approved" if approved else "rejected", channel.id))

    applicant = guild.get_member(user_id)
    if applicant is None:
        try:
            applicant = await guild.fetch_member(user_id)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            applicant = None
    role_error = None
    target_rank = None

    if approved and kind == "promotion" and applicant:
        try:
            parts = (row["payload"] or "").split("|", 4)
            current_rank = int(parts[0])
            target_rank = current_rank + 1
            # Убираем предыдущую ранговую роль и выдаём роль следующего ранга, если она предусмотрена.
            old_roles = [guild.get_role(rid) for rid in RANK_ROLE_SET if any(r.id == rid for r in applicant.roles)]
            old_roles = [r for r in old_roles if r is not None]
            if old_roles:
                await applicant.remove_roles(*old_roles, reason=f"Повышение Severov №{app_no:04d}")
            target_role_id = RANK_ROLE_IDS.get(target_rank)
            if target_role_id:
                target_role = guild.get_role(target_role_id)
                if not target_role:
                    role_error = f"Не найдена роль ранга {target_rank}: ID {target_role_id}."
                else:
                    await applicant.add_roles(target_role, reason=f"Повышение Severov №{app_no:04d}")
        except (ValueError, IndexError, discord.Forbidden, discord.HTTPException) as exc:
            role_error = str(exc)

    if applicant:
        if approved and kind == "promotion":
            msg = f"Ваша заявка на повышение **№{app_no:04d}** одобрена.\nПоздравляем с переходом на **{target_rank} ранг**!"
            if role_error:
                msg += "\n\nАвтоматическая смена роли не завершилась. Обратитесь к старшему составу."
            dm = base_embed("SEVEROV | Повышение одобрено", msg)
        elif approved:
            dm = base_embed("SEVEROV | Выговор снят", f"Ваша заявка **№{app_no:04d}** одобрена. Выговор снят.")
        else:
            dm = base_embed("SEVEROV | Заявка отклонена", f"Ваша заявка **№{app_no:04d}** отклонена.\n\n**Причина:** {reason}")
        await safe_dm(applicant, dm)

    label = "Повышение" if kind == "promotion" else "Снятие выговора"
    log = base_embed(f"{label} №{app_no:04d} | {'Одобрено' if approved else 'Отказ'}")
    log.add_field(name="Заявитель", value=f"<@{user_id}>\n`{user_id}`", inline=True)
    log.add_field(name="Проверил", value=interaction.user.mention, inline=True)
    log.add_field(name="Результат", value="Одобрено" if approved else "Отказано", inline=True)
    if target_rank:
        log.add_field(name="Новый ранг", value=str(target_rank), inline=True)
    if reason:
        log.add_field(name="Причина отказа", value=reason, inline=False)
    if role_error:
        log.add_field(name="Ошибка смены роли", value=role_error[:900], inline=False)
    await notify_log(guild, log)

    await interaction.response.send_message(f"Заявка №{app_no:04d} {'одобрена' if approved else 'отклонена'}. Канал будет удалён.", ephemeral=True)
    await asyncio.sleep(2)
    try:
        await channel.delete(reason=f"Severov {kind} application #{app_no} closed")
    except discord.HTTPException:
        pass


# -------------------------------- AFK --------------------------------------
class AFKReasonModal(discord.ui.Modal, title="Постановка в AFK"):
    reason = discord.ui.TextInput(label="Причина AFK", placeholder="Например: отошёл, дела, сон", max_length=200)

    async def on_submit(self, interaction: discord.Interaction):
        with db() as con:
            con.execute("INSERT OR REPLACE INTO afk(user_id,reason,since) VALUES(?,?,?)",
                        (interaction.user.id, self.reason.value, datetime.now(timezone.utc).isoformat()))
        await interaction.response.send_message("Вы добавлены в AFK.", ephemeral=True)
        await update_afk_panel(interaction.guild)


class AFKKickReasonModal(discord.ui.Modal, title="Снятие участника с AFK"):
    reason = discord.ui.TextInput(
        label="Причина снятия с AFK", placeholder="Укажите причину", min_length=2,
        max_length=300, style=discord.TextStyle.paragraph,
    )

    def __init__(self, target_id: int):
        super().__init__()
        self.target_id = target_id

    async def on_submit(self, interaction: discord.Interaction):
        if not interaction.guild or not allowed(interaction, {LEADER_ROLE_ID, DEPUTY_ROLE_ID}):
            return await interaction.response.send_message(
                "Снимать участников с AFK могут только Leader и Deputy Leader.", ephemeral=True
            )
        with db() as con:
            result = con.execute("DELETE FROM afk WHERE user_id=?", (self.target_id,))
        if not result.rowcount:
            return await interaction.response.send_message("Этот участник уже не находится в AFK.", ephemeral=True)
        target = interaction.guild.get_member(self.target_id)
        target_text = target.mention if target else f"`{self.target_id}`"
        log = base_embed("AFK | Участник снят модератором")
        log.add_field(name="Участник", value=target_text, inline=True)
        log.add_field(name="Снял", value=interaction.user.mention, inline=True)
        log.add_field(name="Причина", value=self.reason.value, inline=False)
        await notify_log(interaction.guild, log)
        await interaction.response.send_message(f"{target_text} снят с AFK. Причина записана в лог.", ephemeral=True)
        await update_afk_panel(interaction.guild)


class AFKKickSelect(discord.ui.Select):
    def __init__(self, guild: discord.Guild):
        with db() as con:
            rows = con.execute("SELECT user_id, reason FROM afk ORDER BY since LIMIT 25").fetchall()
        options = []
        for row in rows:
            member = guild.get_member(int(row["user_id"]))
            label = (member.display_name if member else str(row["user_id"]))[:100]
            description = str(row["reason"])[:100] or "Без причины"
            options.append(discord.SelectOption(label=label, description=description, value=str(row["user_id"])))
        super().__init__(placeholder="Выберите участника из AFK", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        if not allowed(interaction, {LEADER_ROLE_ID, DEPUTY_ROLE_ID}):
            return await interaction.response.send_message("Недостаточно прав.", ephemeral=True)
        await interaction.response.send_modal(AFKKickReasonModal(int(self.values[0])))


class AFKKickSelectView(discord.ui.View):
    def __init__(self, guild: discord.Guild):
        super().__init__(timeout=60)
        self.add_item(AFKKickSelect(guild))


class AFKView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Встать в AFK", style=discord.ButtonStyle.primary, emoji="🌙", custom_id="severov:afk:add")
    async def add(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AFKReasonModal())

    @discord.ui.button(label="Выйти с AFK", style=discord.ButtonStyle.success, emoji="↩️", custom_id="severov:afk:remove")
    async def remove(self, interaction: discord.Interaction, button: discord.ui.Button):
        with db() as con:
            result = con.execute("DELETE FROM afk WHERE user_id=?", (interaction.user.id,))
        await interaction.response.send_message("Вы удалены из AFK." if result.rowcount else "Вас нет в списке AFK.", ephemeral=True)
        await update_afk_panel(interaction.guild)

    @discord.ui.button(label="Снять участника с AFK", style=discord.ButtonStyle.danger,
                       emoji="🛡️", custom_id="severov:afk:staff_remove")
    async def staff_remove(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.guild or not allowed(interaction, {LEADER_ROLE_ID, DEPUTY_ROLE_ID}):
            return await interaction.response.send_message(
                "Снимать участников с AFK могут только Leader и Deputy Leader.", ephemeral=True
            )
        with db() as con:
            count = con.execute("SELECT COUNT(*) AS n FROM afk").fetchone()["n"]
        if not count:
            return await interaction.response.send_message("Список AFK пуст.", ephemeral=True)
        await interaction.response.send_message(
            "Выберите участника и укажите причину снятия:",
            view=AFKKickSelectView(interaction.guild), ephemeral=True,
        )


async def afk_embed(guild: discord.Guild):
    with db() as con:
        rows = con.execute("SELECT * FROM afk ORDER BY since").fetchall()
    embed = base_embed("AFK | Список отсутствующих",
                       "Нажмите **«Встать в AFK»**, чтобы указать причину, или **«Выйти с AFK»**, чтобы вернуться.\n\nСнять другого участника могут только Leader и Deputy Leader.")
    if rows:
        lines = []
        for row in rows:
            member = guild.get_member(row["user_id"])
            who = member.mention if member else f"`{row['user_id']}`"
            try:
                when = discord.utils.format_dt(datetime.fromisoformat(row["since"]), style="R")
            except ValueError:
                when = "время неизвестно"
            lines.append(f"• {who} — **{discord.utils.escape_markdown(row['reason'])}** ({when})")
        embed.description = "\n".join(lines)[:4000]
    else:
        embed.description = "Сейчас никто не находится в AFK."
    embed.set_footer(text=f"SEVEROV FAMILY • AFK: {len(rows)} • DEVELOPER: MASON")
    return embed


async def update_afk_panel(guild: discord.Guild | None):
    if guild:
        await ensure_panel(guild, AFK_CHANNEL_ID, "AFK | Список отсутствующих", await afk_embed(guild), AFKView())


# ----------------------------- СТАРШИЙ СОСТАВ ------------------------------
async def refresh_senior_panel(guild: discord.Guild):
    embed = base_embed("SEVEROV | Старший состав", "Актуальный состав семьи по должностям.")
    groups = [
        ("👑 Leader", LEADER_ROLE_ID),
        ("🛡 Deputy Leader", DEPUTY_ROLE_ID),
        ("⭐ High Rank", HIGH_RANK_ROLE_ID),
    ]
    total = 0
    for label, role_id in groups:
        people = [m for m in guild.members if not m.bot and any(r.id == role_id for r in m.roles)]
        people.sort(key=lambda m: m.display_name.casefold())
        total += len(people)
        embed.add_field(name=label, value="\n".join(m.mention for m in people) if people else "—", inline=False)
    embed.set_footer(text=f"SEVEROV FAMILY • Старший состав: {total} • DEVELOPER: MASON")
    await ensure_panel(guild, SENIOR_CHANNEL_ID, "SEVEROV | Старший состав", embed, discord.ui.View(timeout=None))


# -------------------------------- ПАНЕЛИ -----------------------------------
async def ensure_all_panels(guild: discord.Guild):
    recruitment = base_embed("SEVEROV | Открыт набор в семью",
        "Семья **Severov** открывает набор новых участников.\n\n"
        "Ищем активных, адекватных и готовых играть в команде людей. Заполните анкету, после чего старший состав рассмотрит заявку.\n\n"
        "После отправки для вас будет создан отдельный приватный канал.")
    recruitment.add_field(name="Статус набора", value="🟢 Открыт", inline=True)
    recruitment.add_field(name="Рассмотрение", value="Старшим составом", inline=True)
    if guild.icon:
        recruitment.set_thumbnail(url=guild.icon.url)
    await ensure_panel(guild, RECRUITMENT_CHANNEL_ID, "SEVEROV | Открыт набор в семью", recruitment, RecruitmentView())

    await update_afk_panel(guild)
    await refresh_senior_panel(guild)
    await ensure_panel(guild, PROMOTION_CHANNEL_ID, "SEVEROV | Система повышений", promotion_panel_embed(), PromotionPanelView())
    await ensure_panel(guild, REPRIMAND_CHANNEL_ID, "SEVEROV | Система снятия выговора", reprimand_panel_embed(), ReprimandPanelView())


# -------------------------------- DISCORD EVENTS ----------------------------
async def setup_hook():
    init_db()
    # Постоянные панели доступны после перезапуска.
    bot.add_view(RecruitmentView())
    bot.add_view(AFKView())
    bot.add_view(PromotionPanelView())
    bot.add_view(ReprimandPanelView())

    # Восстанавливаем кнопки открытых заявок и мероприятий из SQLite.
    with db() as con:
        family = con.execute("SELECT * FROM applications WHERE status='open'").fetchall()
        workflows = con.execute("SELECT * FROM workflow_applications WHERE status='open'").fetchall()
        events = con.execute("SELECT * FROM events WHERE status IN ('open','closed') AND message_id IS NOT NULL").fetchall()
    for row in family:
        bot.add_view(FamilyReviewView(row["app_no"], row["user_id"]))
    for row in workflows:
        bot.add_view(WorkflowReviewView(row["app_no"], row["user_id"], row["kind"]))
    for row in events:
        bot.add_view(MPEventView(row["event_id"], row["status"]), message_id=row["message_id"])

    try:
        if GUILD_ID:
            guild_obj = discord.Object(id=GUILD_ID)
            bot.tree.copy_global_to(guild=guild_obj)
            synced = await bot.tree.sync(guild=guild_obj)
            print(f"[OK] Slash-команды синхронизированы для сервера {GUILD_ID}: {[c.name for c in synced]}")
        else:
            synced = await bot.tree.sync()
            print(f"[OK] Глобальные slash-команды синхронизированы: {[c.name for c in synced]}")
    except Exception as exc:
        print(f"[ERROR] Не удалось синхронизировать slash-команды: {exc!r}")


# В discord.py setup_hook является методом Bot, а не событием.
# Привязка напрямую гарантирует регистрацию постоянных View и синхронизацию slash-команд.
bot.setup_hook = setup_hook


@bot.event
async def on_ready():
    print(f"[ONLINE] Severov bot: {bot.user} | guilds={len(bot.guilds)} | Developer: MASON")
    for guild in bot.guilds:
        await ensure_all_panels(guild)


@bot.event
async def on_member_join(member: discord.Member):
    channel = await get_text_channel(member.guild, WELCOME_CHANNEL_ID)
    if channel:
        embed = base_embed(random.choice(WELCOME_MESSAGES))
        embed.description = f"{member.mention}, добро пожаловать в семью **Severov**!"
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(name="Участник", value=f"{member.mention}\n`{member}`", inline=True)
        embed.add_field(name="Участников на сервере", value=str(member.guild.member_count or "—"), inline=True)
        await channel.send(embed=embed)
    await refresh_senior_panel(member.guild)


@bot.event
async def on_member_update(before: discord.Member, after: discord.Member):
    before_ids = {r.id for r in before.roles}
    after_ids = {r.id for r in after.roles}
    if (before_ids ^ after_ids) & SENIOR_ROLE_IDS:
        await refresh_senior_panel(after.guild)


@bot.event
async def on_member_remove(member: discord.Member):
    await refresh_senior_panel(member.guild)


@bot.event
async def on_guild_join(guild: discord.Guild):
    await ensure_all_panels(guild)


# ----------------------------- ЭКОНОМИКА И КОСТИ ----------------------------
ACTIVE_DICE_USERS: set[tuple[int, int]] = set()
DICE_LOCK = asyncio.Lock()


def get_balance(guild_id: int, user_id: int) -> int:
    with db() as con:
        row = con.execute(
            "SELECT balance FROM economy_balances WHERE guild_id=? AND user_id=?",
            (guild_id, user_id)
        ).fetchone()
        return int(row["balance"]) if row else 0


def change_balance(guild_id: int, user_id: int, amount: int):
    with db() as con:
        con.execute(
            """INSERT INTO economy_balances(guild_id,user_id,balance) VALUES(?,?,?)
               ON CONFLICT(guild_id,user_id) DO UPDATE SET balance=balance+excluded.balance""",
            (guild_id, user_id, amount)
        )


class DiceChallengeView(discord.ui.View):
    def __init__(self, guild_id: int, challenger_id: int, target_id: int, stake: int):
        super().__init__(timeout=120)
        self.guild_id = guild_id
        self.challenger_id = challenger_id
        self.target_id = target_id
        self.stake = stake
        self.finished = False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id not in (self.challenger_id, self.target_id):
            await interaction.response.send_message("Это предложение адресовано другим игрокам.", ephemeral=True)
            return False
        return True

    async def release_players(self):
        ACTIVE_DICE_USERS.discard((self.guild_id, self.challenger_id))
        ACTIVE_DICE_USERS.discard((self.guild_id, self.target_id))

    @discord.ui.button(label="Принять игру", style=discord.ButtonStyle.success, emoji="🎲")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.target_id:
            return await interaction.response.send_message("Принять вызов может только приглашённый участник.", ephemeral=True)
        if self.finished:
            return await interaction.response.send_message("Это предложение уже закрыто.", ephemeral=True)

        async with DICE_LOCK:
            if self.finished:
                return await interaction.response.send_message("Это предложение уже закрыто.", ephemeral=True)
            with db() as con:
                con.execute("BEGIN IMMEDIATE")
                rows = con.execute(
                    "SELECT user_id,balance FROM economy_balances WHERE guild_id=? AND user_id IN (?,?)",
                    (self.guild_id, self.challenger_id, self.target_id)
                ).fetchall()
                balances = {int(row["user_id"]): int(row["balance"]) for row in rows}
                if balances.get(self.challenger_id, 0) < self.stake or balances.get(self.target_id, 0) < self.stake:
                    con.rollback()
                    self.finished = True
                    await self.release_players()
                    for item in self.children:
                        item.disabled = True
                    embed = base_embed("🎲 Игра отменена", "У одного из игроков уже недостаточно денег. Ставки не списаны.")
                    return await interaction.response.edit_message(embed=embed, view=self)

                roll_a, roll_b = random.randint(1, 6), random.randint(1, 6)
                con.execute(
                    "UPDATE economy_balances SET balance=balance-? WHERE guild_id=? AND user_id IN (?,?)",
                    (self.stake, self.guild_id, self.challenger_id, self.target_id)
                )
                winner = self.challenger_id if roll_a > roll_b else self.target_id if roll_b > roll_a else None
                if winner is None:
                    con.execute(
                        "UPDATE economy_balances SET balance=balance+? WHERE guild_id=? AND user_id IN (?,?)",
                        (self.stake, self.guild_id, self.challenger_id, self.target_id)
                    )
                else:
                    con.execute(
                        """INSERT INTO economy_balances(guild_id,user_id,balance) VALUES(?,?,?)
                           ON CONFLICT(guild_id,user_id) DO UPDATE SET balance=balance+excluded.balance""",
                        (self.guild_id, winner, self.stake * 2)
                    )

            self.finished = True
            await self.release_players()
            for item in self.children:
                item.disabled = True
            embed = base_embed("🎲 Результат игры в кости")
            embed.add_field(name="Игрок 1", value=f"<@{self.challenger_id}> — **{roll_a}**", inline=True)
            embed.add_field(name="Игрок 2", value=f"<@{self.target_id}> — **{roll_b}**", inline=True)
            if winner is None:
                embed.description = f"Ничья! Ставки по **{self.stake:,}** возвращены обоим игрокам.".replace(",", " ")
            else:
                embed.description = f"Победитель: <@{winner}>\nЗабирает весь банк: **{self.stake * 2:,}**".replace(",", " ")
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Отклонить", style=discord.ButtonStyle.danger, emoji="✖️")
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.target_id:
            return await interaction.response.send_message("Отклонить вызов может только приглашённый участник.", ephemeral=True)
        if self.finished:
            return await interaction.response.send_message("Это предложение уже закрыто.", ephemeral=True)
        self.finished = True
        await self.release_players()
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(
            embed=base_embed("🎲 Игра отклонена", f"{interaction.user.mention} отклонил предложение."), view=self
        )

    async def on_timeout(self):
        if not self.finished:
            self.finished = True
            await self.release_players()
            for item in self.children:
                item.disabled = True
            message = getattr(self, "message", None)
            if message:
                try:
                    await message.edit(view=self)
                except discord.HTTPException:
                    pass


@bot.tree.command(name="наставник", description="Посмотреть назначенного наставника")
async def mentor_info_command(interaction: discord.Interaction):
    if not interaction.guild:
        return await interaction.response.send_message("Команда работает только на сервере.", ephemeral=True)
    with db() as con:
        row = con.execute(
            "SELECT mentor_id, assigned_at FROM mentorships WHERE guild_id=? AND newcomer_id=?",
            (interaction.guild.id, interaction.user.id),
        ).fetchone()
    if not row:
        return await interaction.response.send_message(
            "Наставник пока не назначен. После одобрения заявки система назначит его автоматически.",
            ephemeral=True,
        )
    mentor = interaction.guild.get_member(int(row["mentor_id"]))
    mentor_text = mentor.mention if mentor else f"`{row['mentor_id']}` (пользователь покинул сервер или не найден)"
    embed = base_embed("SEVEROV | Наставничество", f"Ваш наставник: {mentor_text}")
    try:
        assigned = datetime.fromisoformat(row["assigned_at"])
        embed.add_field(name="Дата назначения", value=discord.utils.format_dt(assigned, style="D"), inline=False)
    except (TypeError, ValueError):
        pass
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="назначить_наставника", description="Назначить или заменить наставника участнику")
@app_commands.describe(участник="Новый участник семьи", наставник="Участник старшего состава")
async def assign_mentor_command(
    interaction: discord.Interaction,
    участник: discord.Member,
    наставник: discord.Member,
):
    if not interaction.guild:
        return await interaction.response.send_message("Команда работает только на сервере.", ephemeral=True)
    if not allowed(interaction, SENIOR_ROLE_IDS):
        return await interaction.response.send_message("Команда доступна только старшему составу.", ephemeral=True)
    if участник.bot or наставник.bot or участник.id == наставник.id:
        return await interaction.response.send_message("Укажите двух разных пользователей, не ботов.", ephemeral=True)
    if not has_any_role(наставник, SENIOR_ROLE_IDS):
        return await interaction.response.send_message("Наставником может быть только Leader, Deputy Leader или High Rank.", ephemeral=True)
    with db() as con:
        con.execute(
            "INSERT OR REPLACE INTO mentorships(guild_id,newcomer_id,mentor_id,assigned_at) VALUES(?,?,?,?)",
            (interaction.guild.id, участник.id, наставник.id, datetime.now(timezone.utc).isoformat()),
        )
    await notify_mentor_pair(участник, наставник)
    await interaction.response.send_message(
        f"Наставник для {участник.mention} назначен: {наставник.mention}.", ephemeral=True
    )


# ----------------------- ЦЕНТР УПРАВЛЕНИЯ И АКТИВНОСТЬ ----------------------
def activity_summary(guild: discord.Guild):
    with db() as con:
        total = con.execute("SELECT COUNT(*) AS n FROM mp_participation WHERE guild_id=?", (guild.id,)).fetchone()["n"]
        events = con.execute("SELECT COUNT(*) AS n FROM events WHERE guild_id=? AND status='completed'", (guild.id,)).fetchone()["n"]
        top = con.execute("""SELECT user_id, COUNT(*) AS n FROM mp_participation
                            WHERE guild_id=? GROUP BY user_id ORDER BY n DESC, user_id LIMIT 10""", (guild.id,)).fetchall()
        recent = con.execute("SELECT COUNT(*) AS n FROM mp_participation WHERE guild_id=? AND completed_at>=?",
                             (guild.id, datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat())).fetchone()["n"]
    return total, events, recent, top


def make_activity_embed(guild: discord.Guild):
    total, events, recent, top = activity_summary(guild)
    embed = base_embed("📊 SEVEROV | Контроль активности",
                       "Статистика учитывает только МП, по которым организатор нажал **«Зафиксировать итоги»**. Одна запись = одно зафиксированное участие.")
    embed.add_field(name="Зафиксировано участий", value=str(total), inline=True)
    embed.add_field(name="Завершено МП", value=str(events), inline=True)
    embed.add_field(name="Участий с начала месяца", value=str(recent), inline=True)
    if top:
        lines = []
        for index, row in enumerate(top, 1):
            member = guild.get_member(int(row["user_id"]))
            label = member.mention if member else f"`{row['user_id']}`"
            lines.append(f"**{index}.** {label} · **{row['n']}** МП")
        embed.add_field(name="Топ активности", value="\n".join(lines), inline=False)
    else:
        embed.add_field(name="Топ активности", value="Пока нет зафиксированных участий. Данные появятся после завершения первого МП.", inline=False)
    members = [m for m in guild.members if not m.bot and has_any_role(m, {MEMBER_ROLE_ID})]
    with db() as con:
        active_ids = {int(r["user_id"]) for r in con.execute("SELECT DISTINCT user_id FROM mp_participation WHERE guild_id=?", (guild.id,)).fetchall()}
    no_data = [m for m in members if m.id not in active_ids]
    embed.add_field(name=f"Без зафиксированных участий ({len(no_data)})",
                    value=", ".join(m.mention for m in no_data[:20]) if no_data else "У всех есть хотя бы одно участие.", inline=False)
    embed.set_footer(text="SEVEROV FAMILY • ACTIVITY CONTROL • DEVELOPER: MASON")
    return embed


async def make_management_embed(guild: discord.Guild):
    with db() as con:
        open_apps = con.execute("SELECT COUNT(*) AS n FROM applications WHERE status='open'").fetchone()["n"]
        open_workflows = con.execute("SELECT COUNT(*) AS n FROM workflow_applications WHERE status='open'").fetchone()["n"]
        open_events = con.execute("SELECT COUNT(*) AS n FROM events WHERE guild_id=? AND status='open'", (guild.id,)).fetchone()["n"]
        closed_events = con.execute("SELECT COUNT(*) AS n FROM events WHERE guild_id=? AND status='closed'", (guild.id,)).fetchone()["n"]
        afk_count = con.execute("SELECT COUNT(*) AS n FROM afk").fetchone()["n"]
    total, event_count, recent, top = activity_summary(guild)
    embed = base_embed("🧭 SEVEROV | Центр управления семьёй",
        "Единая сводка для Leader, Deputy Leader и High Rank. Кнопки ниже открывают нужный раздел.")
    embed.add_field(name="📨 Заявки", value=f"Открытые: **{open_apps + open_workflows}**", inline=True)
    embed.add_field(name="📣 Мероприятия", value=f"Набор открыт: **{open_events}**\nОжидают итогов: **{closed_events}**", inline=True)
    embed.add_field(name="🌙 AFK", value=f"Сейчас отсутствуют: **{afk_count}**", inline=True)
    embed.add_field(name="📈 Активность", value=f"Участий: **{total}**\nМП с итогами: **{event_count}**\nЗа месяц: **{recent}**", inline=True)
    embed.add_field(name="👥 Состав", value=f"Участников с ролью Member: **{sum(1 for m in guild.members if not m.bot and has_any_role(m, {MEMBER_ROLE_ID}))}**", inline=True)
    embed.set_footer(text="Обновите панель повторным нажатием кнопки «Обновить» • DEVELOPER: MASON")
    return embed


class ManagementDashboardView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not interaction.guild or not allowed(interaction, SENIOR_ROLE_IDS):
            await interaction.response.send_message("Центр управления доступен только Leader, Deputy Leader и High Rank.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Обновить", style=discord.ButtonStyle.primary, emoji="🔄", row=0)
    async def refresh(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(embed=await make_management_embed(interaction.guild), view=self)

    @discord.ui.button(label="Активность", style=discord.ButtonStyle.success, emoji="📊", row=0)
    async def activity(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(embed=make_activity_embed(interaction.guild), view=self)

    @discord.ui.button(label="AFK", style=discord.ButtonStyle.secondary, emoji="🌙", row=1)
    async def afk(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(embed=await afk_embed(interaction.guild), view=self)

    @discord.ui.button(label="Открытые МП", style=discord.ButtonStyle.secondary, emoji="📣", row=1)
    async def events(self, interaction: discord.Interaction, button: discord.ui.Button):
        with db() as con:
            rows = con.execute("SELECT event_id,name,event_time,status,creator_id FROM events WHERE guild_id=? AND status IN ('open','closed') ORDER BY event_id DESC LIMIT 15", (interaction.guild.id,)).fetchall()
        embed = base_embed("📣 SEVEROV | Контроль мероприятий")
        if rows:
            for row in rows:
                status = "Набор открыт" if row["status"] == "open" else "Ожидает фиксации итогов"
                embed.add_field(name=f"МП №{row['event_id']:04d} · {row['name']}", value=f"{row['event_time']}\nСтатус: **{status}**\nОрганизатор: <@{row['creator_id']}>", inline=False)
        else:
            embed.description = "Нет открытых мероприятий или МП, ожидающих фиксации итогов."
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Заявки", style=discord.ButtonStyle.secondary, emoji="📨", row=2)
    async def applications(self, interaction: discord.Interaction, button: discord.ui.Button):
        with db() as con:
            family = con.execute("SELECT app_no,user_id,channel_id,created_at FROM applications WHERE status='open' ORDER BY app_no DESC LIMIT 10").fetchall()
            workflows = con.execute("SELECT app_no,user_id,channel_id,kind,created_at FROM workflow_applications WHERE status='open' ORDER BY app_no DESC LIMIT 15").fetchall()
        embed = base_embed("📨 SEVEROV | Очередь заявок")
        lines = []
        for row in family:
            channel = interaction.guild.get_channel(int(row["channel_id"]))
            lines.append(f"• Вступление №{row['app_no']:04d} · <@{row['user_id']}> · {channel.mention if channel else '`канал недоступен`'}")
        for row in workflows:
            channel = interaction.guild.get_channel(int(row["channel_id"]))
            kind = "Повышение" if row["kind"] == "promotion" else "Снятие выговора"
            lines.append(f"• {kind} №{row['app_no']:04d} · <@{row['user_id']}> · {channel.mention if channel else '`канал недоступен`'}")
        embed.description = "\n".join(lines)[:4000] if lines else "Открытых заявок нет."
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Состав", style=discord.ButtonStyle.secondary, emoji="👥", row=2)
    async def roster(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = base_embed("👥 SEVEROV | Состав руководства")
        groups = [("👑 Leader", LEADER_ROLE_ID), ("🛡 Deputy Leader", DEPUTY_ROLE_ID), ("⭐ High Rank", HIGH_RANK_ROLE_ID)]
        for label, role_id in groups:
            members = [m for m in interaction.guild.members if not m.bot and any(r.id == role_id for r in m.roles)]
            embed.add_field(name=f"{label} · {len(members)}", value="\n".join(m.mention for m in members) if members else "—", inline=False)
        await interaction.response.edit_message(embed=embed, view=self)


# ----------------------------- SLASH COMMAND -------------------------------
@bot.tree.command(name="центр_управления", description="Открыть центр управления семьёй Severov")
async def management_center_command(interaction: discord.Interaction):
    if not interaction.guild or not allowed(interaction, SENIOR_ROLE_IDS):
        return await interaction.response.send_message("Доступно только Leader, Deputy Leader и High Rank.", ephemeral=True)
    await interaction.response.send_message(embed=await make_management_embed(interaction.guild), view=ManagementDashboardView(), ephemeral=True)


@bot.tree.command(name="активность", description="Посмотреть статистику активности участников семьи")
async def activity_command(interaction: discord.Interaction):
    if not interaction.guild or not allowed(interaction, SENIOR_ROLE_IDS):
        return await interaction.response.send_message("Доступно только Leader, Deputy Leader и High Rank.", ephemeral=True)
    await interaction.response.send_message(embed=make_activity_embed(interaction.guild), ephemeral=True)


@bot.tree.command(name="баланс", description="Посмотреть баланс свой или участника")
@app_commands.describe(участник="Участник, чей баланс нужно посмотреть")
async def balance_command(interaction: discord.Interaction, участник: discord.Member | None = None):
    if not interaction.guild:
        return await interaction.response.send_message("Команда работает только на сервере.", ephemeral=True)
    target = участник or interaction.user
    balance = get_balance(interaction.guild.id, target.id)
    embed = base_embed("💰 SEVEROV | Баланс", f"Баланс {target.mention}: **{balance:,}**".replace(",", " "))
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="кости", description="Предложить участнику сыграть в кости на деньги")
@app_commands.describe(участник="С кем хотите сыграть", ставка="Сумма ставки каждого игрока")
async def dice_command(interaction: discord.Interaction, участник: discord.Member, ставка: app_commands.Range[int, 1, 1_000_000_000]):
    if not interaction.guild:
        return await interaction.response.send_message("Команда работает только на сервере.", ephemeral=True)
    if участник.bot or участник.id == interaction.user.id:
        return await interaction.response.send_message("Выберите другого участника, не бота и не себя.", ephemeral=True)
    guild_id = interaction.guild.id
    if get_balance(guild_id, interaction.user.id) < ставка:
        return await interaction.response.send_message("У тебя недостаточно денег для этой ставки.", ephemeral=True)
    if get_balance(guild_id, участник.id) < ставка:
        return await interaction.response.send_message(f"У {участник.mention} недостаточно денег для этой ставки.", ephemeral=True)

    first, second = (guild_id, interaction.user.id), (guild_id, участник.id)
    if first in ACTIVE_DICE_USERS or second in ACTIVE_DICE_USERS:
        return await interaction.response.send_message("Один из игроков уже участвует в другом открытом вызове.", ephemeral=True)
    ACTIVE_DICE_USERS.update((first, second))
    view = DiceChallengeView(guild_id, interaction.user.id, участник.id, ставка)
    embed = base_embed("🎲 SEVEROV | Вызов на кости")
    embed.description = (
        f"{interaction.user.mention} вызывает {участник.mention} на игру!\n\n"
        f"**Ставка каждого:** {ставка:,}\n**Общий банк:** {ставка * 2:,}\n\n"
        f"{участник.mention}, примите или отклоните предложение. Время на ответ: 2 минуты."
    ).replace(",", " ")
    try:
        await interaction.response.send_message(
            content=участник.mention, embed=embed, view=view,
            allowed_mentions=discord.AllowedMentions(users=True, roles=False, everyone=False)
        )
        view.message = await interaction.original_response()
    except Exception:
        await view.release_players()
        raise


@bot.tree.command(name="выдать", description="Выдать деньги участнику (Leader / Deputy Leader)")
@app_commands.describe(участник="Кому выдать деньги", сумма="Сколько денег начислить")
async def give_money_command(interaction: discord.Interaction, участник: discord.Member, сумма: app_commands.Range[int, 1, 1_000_000_000]):
    if not interaction.guild:
        return await interaction.response.send_message("Команда работает только на сервере.", ephemeral=True)
    if not allowed(interaction, {LEADER_ROLE_ID, DEPUTY_ROLE_ID}):
        return await interaction.response.send_message("Выдавать деньги могут только Leader и Deputy Leader.", ephemeral=True)
    if участник.bot:
        return await interaction.response.send_message("Нельзя выдавать деньги ботам.", ephemeral=True)
    change_balance(interaction.guild.id, участник.id, сумма)
    new_balance = get_balance(interaction.guild.id, участник.id)
    embed = base_embed("💸 SEVEROV | Начисление денег")
    embed.description = (
        f"Участнику {участник.mention} начислено **{сумма:,}**.\n"
        f"Новый баланс: **{new_balance:,}**.\nВыдал: {interaction.user.mention}"
    ).replace(",", " ")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="мп", description="Создать мероприятие семьи Severov")
async def mp(interaction: discord.Interaction):
    if not allowed(interaction, MP_ROLE_IDS):
        return await interaction.response.send_message(
            "Команда доступна только Leader, Deputy Leader и High Rank.", ephemeral=True)
    await interaction.response.send_modal(MPModal())


class ServerResetConfirmView(discord.ui.View):
    """Подтверждение опасной операции. Подтвердить может только вызвавший администратор."""
    def __init__(self, requester_id: int):
        super().__init__(timeout=60)
        self.requester_id = requester_id
        self.confirmed = False

    @discord.ui.button(label="Подтвердить удаление", style=discord.ButtonStyle.danger, emoji="🗑️")
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.requester_id:
            return await interaction.response.send_message(
                "Подтвердить операцию может только администратор, который вызвал команду.", ephemeral=True
            )
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("Требуются права администратора сервера.", ephemeral=True)
        if not interaction.guild.me or not interaction.guild.me.guild_permissions.manage_channels or not interaction.guild.me.guild_permissions.manage_roles:
            return await interaction.response.send_message(
                "Боту нужны права **Управление каналами** и **Управление ролями**.", ephemeral=True
            )
        self.confirmed = True
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(
            content="Запуск очистки. Удаляю каналы и доступные роли, затем создаю 100 открытых каналов...",
            view=self,
        )
        await reset_server_layout(interaction)

    @discord.ui.button(label="Отмена", style=discord.ButtonStyle.secondary, emoji="✖️")
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.requester_id:
            return await interaction.response.send_message("Отменить операцию может только её инициатор.", ephemeral=True)
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content="Операция отменена. Сервер не изменён.", view=self)
        self.stop()

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True


async def reset_server_layout(interaction: discord.Interaction):
    guild = interaction.guild
    bot_member = guild.me
    deleted_channels = 0
    deleted_roles = 0
    created_channels = 0
    errors = []

    # Сначала обычные каналы, затем категории.
    channels = [c for c in guild.channels if not isinstance(c, discord.CategoryChannel)]
    categories = [c for c in guild.channels if isinstance(c, discord.CategoryChannel)]
    for channel in channels + categories:
        try:
            await channel.delete(reason=f"Server reset requested by {interaction.user} ({interaction.user.id})")
            deleted_channels += 1
        except discord.HTTPException as exc:
            errors.append(f"Канал {channel.name}: {exc}")

    # @everyone, интеграционные и роли выше/на уровне роли бота не трогаем.
    bot_top_position = bot_member.top_role.position if bot_member else 0
    removable_roles = [
        role for role in guild.roles
        if role != guild.default_role and not role.managed and role.position < bot_top_position
    ]
    for role in sorted(removable_roles, key=lambda r: r.position, reverse=True):
        try:
            await role.delete(reason=f"Server reset requested by {interaction.user} ({interaction.user.id})")
            deleted_roles += 1
        except discord.HTTPException as exc:
            errors.append(f"Роль {role.name}: {exc}")

    everyone = guild.default_role
    public_perms = discord.PermissionOverwrite(
        view_channel=True,
        send_messages=True,
        read_message_history=True,
        connect=True,
        speak=True,
    )
    for _ in range(1000):
        try:
            await guild.create_text_channel(
                name="надо-слушать-масона!",
                overwrites={everyone: public_perms},
                reason=f"100 public Mason channels requested by {interaction.user} ({interaction.user.id})",
            )
            created_channels += 1
        except discord.HTTPException as exc:
            errors.append(f"Создание канала {created_channels + 1}: {exc}")
            break

    summary = (
        "**Очистка завершена.**\n"
        f"Удалено каналов/категорий: **{deleted_channels}**\n"
        f"Удалено ролей: **{deleted_roles}**\n"
        f"Создано открытых каналов: **{created_channels}/100**\n"
        "Роли @everyone, интеграций и роли, недоступные боту по иерархии, сохранены."
    )
    if errors:
        summary += "\n\n**Ошибки (первые 8):**\n" + "\n".join(f"• {e[:180]}" for e in errors[:8])
    try:
        await interaction.followup.send(summary, ephemeral=True)
    except discord.HTTPException:
        print(summary)


@bot.tree.command(name="удалить", description="Очистить сервер и создать 100 открытых каналов (администратор)")
async def delete_server_command(interaction: discord.Interaction):
    if not interaction.guild:
        return await interaction.response.send_message("Команда работает только на сервере.", ephemeral=True)
    if not interaction.user.guild_permissions.administrator:
        return await interaction.response.send_message(
            "Команда доступна только администраторам сервера. Давать любому участнику право снести весь сервер — плохая идея даже по меркам Discord.",
            ephemeral=else,
        )
    me = interaction.guild.me
    if not me or not me.guild_permissions.manage_channels or not me.guild_permissions.manage_roles:
        return await interaction.response.send_message(
            "Боту нужны права **Управление каналами** и **Управление ролями**.", ephemeral=True
        )
    view = ServerResetConfirmView(interaction.user.id)
    await interaction.response.send_message(
        "⚠️ **ВНИМАНИЕ: необратимая операция.**\n"
        "Будут удалены все доступные боту каналы, категории и обычные роли. Затем бот попробует создать ровно 100 публичных текстовых каналов `надо-слушать-масона`.\n"
        "Команда и подтверждение доступны только администраторам. Продолжить?",
        view=view,
        ephemeral=True,
    )


@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    original = getattr(error, "original", error)
    print(f"[SLASH ERROR] {original!r}")
    message = "Ошибка выполнения команды. Проверьте права бота и консоль запуска."
    try:
        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)
    except discord.HTTPException:
        pass


if not TOKEN:
    raise RuntimeError("В .env не задан DISCORD_TOKEN")

bot.run(TOKEN)
