from typing import List

from chatbridge.core.config import ClientConfig


class DiscordConfig(ClientConfig):
	bot_token: str = "your.bot.token.here"
	webhook_url: str = "your.discord.server.webhook.url.here"
	# Where the player bust shots are hosted. Either point these two at a directory your
	# own web server exposes (recommended, no upload quota), or leave them empty and set
	# imgbb_key instead. The free imgbb key is rate limited.
	avatar_dir: str = ""
	avatar_base_url: str = ""
	imgbb_key: str = "your.imgbb.api.key.here"
	send_join_as_player: bool = True
	channels_for_command: List[int] = [
		123400000000000000,
		123450000000000000
	]
	channel_for_chat: int = 123400000000000000
	command_prefix: str = '!!'
	client_to_query_stats: str = 'MyClient1'
	client_to_query_online: str = 'MyClient2'
	embed_icon_url: str = 'https://cdn.discordapp.com/emojis/566212479487836160.png'
	server_display_name: str = 'TIS'
