import discord
from discord.ext import commands
import json
import os
from datetime import datetime

TOKEN = "YOUR_BOT_TOKEN"

GUILD_ID = 123456789012345         # Your main guild ID
STAFF_CHANNEL_ID = 234567890123456 # Hidden staff review channel
A2_VERIFIED_ROLE_ID = 345678901234567
BLACKLIST_FILE = "blacklist.json"

# Color scheme
COLORS = {
    "primary": 0x5865F2,    # Blurple
    "success": 0x57F287,    # Green
    "danger": 0xED4245,     # Red
    "warning": 0xFEE75C,    # Yellow
    "info": 0x3498db        # Blue
}

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# -----------------------
# Load / Save Blacklist
# -----------------------
if os.path.exists(BLACKLIST_FILE):
    with open(BLACKLIST_FILE, "r") as f:
        BLACKLIST = json.load(f)
else:
    BLACKLIST = []

def save_blacklist():
    with open(BLACKLIST_FILE, "w") as f:
        json.dump(BLACKLIST, f, indent=4)

# -----------------------
# DM Verification Form
# -----------------------
class VerificationForm(discord.ui.Modal, title="🔐 Server Verification"):
    q1 = discord.ui.TextInput(
        label="Why do you want to join our server?",
        style=discord.TextStyle.paragraph,
        placeholder="Tell us about your interests and what brings you here...",
        min_length=20,
        max_length=500
    )
    q2 = discord.ui.TextInput(
        label="How did you discover us?",
        style=discord.TextStyle.short,
        placeholder="e.g., Friend invite, social media, search engine...",
        max_length=200
    )
    q3 = discord.ui.TextInput(
        label="Additional information (Optional)",
        style=discord.TextStyle.paragraph,
        placeholder="Anything else you'd like staff to know...",
        required=False,
        max_length=300
    )

    def __init__(self, user):
        super().__init__()
        self.user = user

    async def on_submit(self, interaction: discord.Interaction):
        try:
            guild = interaction.client.get_guild(GUILD_ID)
            staff_channel = guild.get_channel(STAFF_CHANNEL_ID)

            # Create detailed embed for staff review
            embed = discord.Embed(
                title="📋 New Verification Request",
                color=COLORS["warning"],
                timestamp=datetime.utcnow()
            )
            
            # User information section
            embed.set_author(
                name=f"{self.user.name}",
                icon_url=self.user.display_avatar.url
            )
            
            embed.add_field(
                name="👤 User Information",
                value=f"**Username:** {self.user.mention}\n"
                      f"**ID:** `{self.user.id}`\n"
                      f"**Account Created:** <t:{int(self.user.created_at.timestamp())}:R>",
                inline=False
            )
            
            # Responses section
            embed.add_field(
                name="❓ Why join?",
                value=f">>> {self.q1}",
                inline=False
            )
            embed.add_field(
                name="🔍 How found?",
                value=f">>> {self.q2}",
                inline=False
            )
            
            if self.q3.value:
                embed.add_field(
                    name="📝 Additional Info",
                    value=f">>> {self.q3}",
                    inline=False
                )
            
            embed.set_footer(text="Verification System")
            embed.set_thumbnail(url=self.user.display_avatar.url)

            view = StaffReviewButtons(self.user.id)
            await staff_channel.send(embed=embed, view=view)

            # Confirmation to user
            confirm_embed = discord.Embed(
                title="✅ Verification Submitted",
                description="Thank you for submitting your verification form!\n\n"
                           "Our staff team will review your application shortly.\n"
                           "You'll be notified once a decision has been made.",
                color=COLORS["success"]
            )
            confirm_embed.set_footer(text="Please be patient • This may take a few hours")
            
            await interaction.response.send_message(embed=confirm_embed, ephemeral=True)
            
        except Exception as e:
            print(f"Error in verification submission: {e}")
            await interaction.response.send_message(
                "❌ An error occurred. Please contact an administrator.",
                ephemeral=True
            )

# -----------------------
# Staff Buttons
# -----------------------
class StaffReviewButtons(discord.ui.View):
    def __init__(self, user_id):
        super().__init__(timeout=None)
        self.user_id = user_id

    def is_staff(self, member: discord.Member):
        return any(role.permissions.administrator for role in member.roles)

    @discord.ui.button(label="✅ Accept", style=discord.ButtonStyle.success)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.is_staff(interaction.user):
            return await interaction.response.send_message(
                "❌ You don't have permission to use this.",
                ephemeral=True
            )

        guild = interaction.guild
        member = guild.get_member(self.user_id)
        role = guild.get_role(A2_VERIFIED_ROLE_ID)

        if member:
            try:
                # Remove all roles except @everyone
                roles_to_remove = [r for r in member.roles if r != guild.default_role]
                if roles_to_remove:
                    await member.remove_roles(*roles_to_remove, reason="Verification accepted")
                await member.add_roles(role, reason="Verification accepted")
                
                # Update original message
                original_embed = interaction.message.embeds[0]
                original_embed.color = COLORS["success"]
                original_embed.add_field(
                    name="✅ Status",
                    value=f"**Accepted** by {interaction.user.mention}\n"
                          f"<t:{int(datetime.utcnow().timestamp())}:R>",
                    inline=False
                )
                await interaction.message.edit(embed=original_embed, view=None)
                
                # Send DM to user
                try:
                    dm_embed = discord.Embed(
                        title="🎉 Verification Approved!",
                        description=f"Welcome to **{guild.name}**!\n\n"
                                   "Your verification has been approved by our staff team.\n"
                                   "You now have full access to the server.",
                        color=COLORS["success"]
                    )
                    dm_embed.set_thumbnail(url=guild.icon.url if guild.icon else None)
                    await member.send(embed=dm_embed)
                except discord.Forbidden:
                    pass
                
                await interaction.response.send_message(
                    f"✅ **Accepted** {member.mention} and assigned verified role.",
                    ephemeral=True
                )
            except Exception as e:
                await interaction.response.send_message(
                    f"❌ Error processing acceptance: {e}",
                    ephemeral=True
                )
        else:
            await interaction.response.send_message(
                "❌ User not found in server.",
                ephemeral=True
            )

    @discord.ui.button(label="❌ Deny", style=discord.ButtonStyle.danger)
    async def deny(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.is_staff(interaction.user):
            return await interaction.response.send_message(
                "❌ You don't have permission to use this.",
                ephemeral=True
            )

        guild = interaction.guild
        member = guild.get_member(self.user_id)
        
        if member:
            try:
                # Update original message
                original_embed = interaction.message.embeds[0]
                original_embed.color = COLORS["danger"]
                original_embed.add_field(
                    name="❌ Status",
                    value=f"**Denied** by {interaction.user.mention}\n"
                          f"<t:{int(datetime.utcnow().timestamp())}:R>",
                    inline=False
                )
                await interaction.message.edit(embed=original_embed, view=None)
                
                # Send DM to user
                try:
                    dm_embed = discord.Embed(
                        title="❌ Verification Denied",
                        description=f"Your verification request for **{guild.name}** has been denied.\n\n"
                                   "If you believe this was a mistake, please contact server staff.",
                        color=COLORS["danger"]
                    )
                    await member.send(embed=dm_embed)
                except discord.Forbidden:
                    pass
                
                await member.kick(reason=f"Verification denied by {interaction.user}")
                
                await interaction.response.send_message(
                    f"❌ **Denied** and kicked user `{member.name}`.",
                    ephemeral=True
                )
            except Exception as e:
                await interaction.response.send_message(
                    f"❌ Error processing denial: {e}",
                    ephemeral=True
                )
        else:
            await interaction.response.send_message(
                "❌ User not found in server.",
                ephemeral=True
            )

    @discord.ui.button(label="⛔ Terminate & Ban", style=discord.ButtonStyle.secondary)
    async def terminate(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.is_staff(interaction.user):
            return await interaction.response.send_message(
                "❌ You don't have permission to use this.",
                ephemeral=True
            )

        guild = interaction.guild
        member = guild.get_member(self.user_id)
        
        try:
            # Update original message
            original_embed = interaction.message.embeds[0]
            original_embed.color = 0x000000  # Black for termination
            original_embed.add_field(
                name="⛔ Status",
                value=f"**Terminated & Blacklisted** by {interaction.user.mention}\n"
                      f"<t:{int(datetime.utcnow().timestamp())}:R>",
                inline=False
            )
            await interaction.message.edit(embed=original_embed, view=None)
            
            if member:
                await member.ban(
                    reason=f"Verification terminated and blacklisted by {interaction.user}",
                    delete_message_days=0
                )
            
            # Add to blacklist
            if self.user_id not in BLACKLIST:
                BLACKLIST.append(self.user_id)
                save_blacklist()
            
            await interaction.response.send_message(
                f"⛔ **Terminated** user `{member.name if member else self.user_id}` - banned and blacklisted.",
                ephemeral=True
            )
        except Exception as e:
            # Still blacklist even if ban fails
            if self.user_id not in BLACKLIST:
                BLACKLIST.append(self.user_id)
                save_blacklist()
            
            await interaction.response.send_message(
                f"⚠️ User blacklisted but error occurred: {e}",
                ephemeral=True
            )

# -----------------------
# Command to start DM verification
# -----------------------
@bot.command()
async def verify(ctx):
    user = ctx.author

    if user.id in BLACKLIST:
        error_embed = discord.Embed(
            title="⛔ Access Denied",
            description="You are blacklisted and cannot verify for this server.",
            color=COLORS["danger"]
        )
        await ctx.reply(embed=error_embed, mention_author=False)
        return

    try:
        embed = discord.Embed(
            title="🔐 Server Verification",
            description="Welcome! To gain access to this server, you need to complete a verification form.\n\n"
                       "**Click the button below** to start the verification process in your DMs.",
            color=COLORS["primary"]
        )
        embed.add_field(
            name="📝 What to expect",
            value="• A few simple questions\n"
                  "• Staff review (usually within a few hours)\n"
                  "• Notification once reviewed",
            inline=False
        )
        embed.set_footer(text="Make sure your DMs are open!")
        
        await user.send(embed=embed, view=OpenFormButton(user))
        
        success_embed = discord.Embed(
            description="✅ Check your DMs! I've sent you the verification form.",
            color=COLORS["success"]
        )
        await ctx.reply(embed=success_embed, mention_author=False, delete_after=10)
        
        try:
            await ctx.message.delete(delay=10)
        except:
            pass
            
    except discord.Forbidden:
        error_embed = discord.Embed(
            title="❌ DMs Disabled",
            description="I cannot send you a DM. Please enable DMs from server members and try again.\n\n"
                       "**How to enable:**\n"
                       "Privacy Settings → Allow direct messages from server members",
            color=COLORS["danger"]
        )
        await ctx.reply(embed=error_embed, mention_author=False)

class OpenFormButton(discord.ui.View):
    def __init__(self, user):
        super().__init__(timeout=None)
        self.user = user

    @discord.ui.button(label="📝 Start Verification", style=discord.ButtonStyle.primary)
    async def open_form(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(VerificationForm(self.user))

# -----------------------
# Prevent blacklisted users from joining
# -----------------------
@bot.event
async def on_member_join(member):
    if member.id in BLACKLIST:
        try:
            await member.ban(reason="Blacklisted user attempted to join")
            
            guild = bot.get_guild(GUILD_ID)
            staff_channel = guild.get_channel(STAFF_CHANNEL_ID)
            
            if staff_channel:
                alert_embed = discord.Embed(
                    title="🚨 Blacklisted User Blocked",
                    description=f"**User:** {member.mention} (`{member.id}`)\n"
                               f"**Action:** Automatically banned upon join",
                    color=COLORS["danger"],
                    timestamp=datetime.utcnow()
                )
                await staff_channel.send(embed=alert_embed)
        except Exception as e:
            print(f"Error banning blacklisted user: {e}")

# -----------------------
# Ready Event
# -----------------------
@bot.event
async def on_ready():
    print(f"✅ Bot is ready!")
    print(f"📝 Logged in as: {bot.user.name} ({bot.user.id})")
    print(f"🔒 Blacklist loaded: {len(BLACKLIST)} user(s)")
    print("─" * 40)
    
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name="for !verify"
        )
    )

bot.run(TOKEN)
