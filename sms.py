import os
import brotli
import requests
import cloudscraper
import asyncio
import traceback
from io import BytesIO
from hashlib import sha1
from datetime import datetime, timedelta
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

bot_token = '8356973740:AAFXLR1ZGrrqZAF2erCU_1SnedCsJk9kVog'
cookiesfile = os.getenv("cookiesfile", "cookies.txt")
POLLING_INTERVAL_SECONDS = int(os.getenv("POLLING_INTERVAL_SECONDS", "5"))
loginurl = 'https://www.ivasms.com/login'
smsapi = "https://www.ivasms.com/portal/sms/received/getsms"
adminchatid = '5958310786'
chatid = ['-1003015475953']
chatidfile = os.getenv("chatidfile", "chatid.json")

def parsefromstring(s: str):
	cookies_ = {}
	for line in s.splitlines():
		line = line.strip()
		if not line or line.startswith("#"):
			continue
		parts = line.split("\t")
		if len(parts) >= 7:
			name = parts[5].strip()
			value = parts[6].strip()
			if name:
				cookies_[name] = value
	return cookies_

def loadfromfile(path: str):
	if not os.path.exists(path):
		return {}
	try:
		with open(path, "r", encoding="utf-8") as f:
			data = f.read()
		return parsefromstring(data)
	except Exception as e:
		print("failed to read cookies file:", e)
	return {}

def loadcookies():
	load = loadfromfile(cookiesfile)
	if load:
		print(f"loaded {len(load)} cookies from file {cookiesfile}.")
		return load
	print("no cookies found in cookies.txt")
	return {}

def cloudscrap():
	try:
		clouds = cloudscraper.create_scraper(allow_brotli=True)
		clouds.headers.update({
			'Host': 'www.ivasms.com',
			'cache-control': 'max-age=0',
			'upgrade-insecure-requests': '1',
			'user-agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Mobile Safari/537.36',
			'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
			'sec-fetch-site': 'same-origin',
			'sec-fetch-mode': 'navigate',
			'sec-fetch-user': '?1',
			'sec-fetch-dest': 'document',
			'sec-ch-ua': '"Chromium";v="127", "Not)A;Brand";v="99", "Microsoft Edge Simulate";v="127", "Lemur";v="127"',
			'sec-ch-ua-mobile': '?1',
			'sec-ch-ua-full-version': '"127.0.6533.144"',
			'sec-ch-ua-arch': '""',
			'sec-ch-ua-platform': '"Android"',
			'sec-ch-ua-platform-version': '"15.0.0"',
			'sec-ch-ua-model': '"V2310"',
			'sec-ch-ua-bitness': '""',
			'sec-ch-ua-full-version-list': '"Chromium";v="127.0.6533.144", "Not)A;Brand";v="99.0.0.0", "Microsoft Edge Simulate";v="127.0.6533.144", "Lemur";v="127.0.6533.144"',
			'referer': 'https://www.ivasms.com/login',
			'accept-encoding': 'gzip, deflate, br, zstd',
			'accept-language': 'id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7',
			'priority': 'u=0, i'
		})
		cookies = loadcookies()
		if cookies:
			clouds.cookies.update(cookies)
		return clouds
	except Exception as e:
		print(e)

def loadchatid():
	if not os.path.exists(chatidfile):
		with open(chatidfile, 'w') as file:
			json.dump(chatid, file)
		return chatid.copy()
	try:
		with open(chatidfile, 'r') as file:
			data = json.loads(file)
			return data if isinstance(data, list) else chatid.copy()
	except Exception as e:
		print(e)
		return chatid.copy()

def savechatid():
	try:
		with open(chatidfile, 'w') as file:
			json.dump(chatid, file, indent = 2)
	except Exception as e:
		print(e)

def loadprocessid():
	if not os.path.exists(statefile):
		return set()
	try:
		with open(statefile, 'r') as file:
			return set(json.loads(file))
	except Exception as e:
		print(e)
		return set()

def saveprocesschatid():
	try:
		load = loadprocessid()
		load.add(statefile)
		with open(statefile, 'w') as file:
			json.dump(list(load), file)
	except Exception as e:
		print(e)

def escape_markdown(text: str) -> str:
	esc = r'\_*[]()~`>#+-=|{}.!'
	return re.sub(f'([{re.escape(esc)}])', r'\\\1', str(text))

def safedecompress(response):
	try:
		enc = (response.headers.get("Content-Encoding") or "").lower()
		print(enc)
		if "br" in enc:
			try:
				import brotli
				return brotli.decompress(response.content).decode(errors="replace")
			except Exception as e:
				print(e)
				pass
		if "gzip" in enc or "deflate" in enc:
			try:
				import gzip
				with BytesIO(resp.content) as bio:
					return gzip.GzipFile(fileobj=bio).read().decode(errors="replace")
			except Exception as e:
				print(e)
				pass
		return response.text
	except Exception as e:
		print(e)
		return getattr(response, "text", "")

async def send_telegram_message(context: ContextTypes.DEFAULT_TYPE, chat_id: str, message_data: dict):
	try:
		time_str = message_data.get("time", "N/A")
		number_str = message_data.get("number", "N/A")
		country_name = message_data.get("country", "N/A")
		flag_emoji = message_data.get("flag", "🏴‍☠️")
		service_name = message_data.get("service", "N/A")
		code_str = message_data.get("code", "N/A")
		full_sms_text = message_data.get("full_sms", "N/A")
		service_emoji = SERVICE_EMOJIS.get(service_name, "❓")
		full_message = (
			f"🔔 *You have successfully received OTP*\n\n"
			f"📞 *Number:* `{escape_markdown(number_str)}`\n"
			f"🔑 *Code:* `{escape_markdown(code_str)}`\n"
			f"🏆 *Service:* {service_emoji} {escape_markdown(service_name)}\n"
			f"🌎 *Country:* {escape_markdown(country_name)} {flag_emoji}\n"
			f"⏳ *Time:* `{escape_markdown(time_str)}`\n\n"
			f"💬 *Message:*\n```\n{full_sms_text}\n```"
		)
		await context.bot.send_message(chat_id=chat_id, text=full_message, parse_mode='MarkdownV2')
	except Exception as e:
		print("telegram send error: ", e)

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
	uid = update.effective_user.id
	if str(uid) in adminchatid:
		await update.message.reply_text("welcome admin!\ncommands: /add_chat <id>, /remove_chat <id>, /list_chats")
	else:
		await update.message.reply_text("you are not authorized.")

async def add_chat_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
	uid = update.effective_user.id
	if str(uid) not in adminchatid:
		await update.message.reply_text("Only admins can use this.")
		return
	try:
		newid = context.args[0]
		chatid = loadchatid()
		if newid not in chatid:
			chatid.append(newid)
			savechatid(chatid)
			await update.message.reply_text(f"added {newid}")
		else:
			await update.message.reply_text("already present.")
	except Exception as e:
		await update.message.reply_text("usage: /add_chat <chatid>")

async def remove_chat_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
	uid = update.effective_user.id
	if str(uid) not in adminchatid:
		await update.message.reply_text("only admins can use this.")
		return
	try:
		id = context.args[0]
		chatid = loadchatid()
		if id in chatid:
			chatid.remove(id)
			savechatid(chatid)
			await update.message.reply_text(f"removed {id}")
		else:
			await update.message.reply_text("not found.")
	except Exception as e:
		await update.message.reply_text(", usage: /remove_chat <chatid>")

async def list_chats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
	uid = update.effective_user.id
	if str(uid) not in adminchatid:
		await update.message.reply_text("only admins can use this.")
		return
	chatid = loadchatid()
	if chatid:
		try:
			msg = "registered chat id:\n" + "\n".join(f"- `{escape_markdown(str(c))}`" for c in chatid)
			await update.message.reply_text(msg, parse_mode='MarkdownV2')
		except Exception as e:
			await update.message.reply_text("registered chat id:\n" + "\n".join(chatid))
	else:
		await update.message.reply_text("no chat id registered.")

def checkcookies(scrap):
	try:
		scraper =  scrap.get(loginurl, timeout = 30, allow_redirects = True)
		text = scraper.text
		print(text)
		low = (scraper or "").lower()
		if any(k in low for k in ("dashboard","logout","/logout")):
			return True, text, scrap
		return False, text, scrap
	except Exception as e:
		print(e)

def fetchsms(scrap, csrftoken):
	try:
		messages = []
		today = datetime.utcnow()
		start_date = today - timedelta(days=1)
		from_date_str, to_date_str = start_date.strftime('%m/%d/%Y'), today.strftime('%m/%d/%Y')
		first_payload = {'from': from_date_str, 'to': to_date_str, '_token': csrftoken}
		summary_res = scrap.post(smsapi, data=first_payload, timeout=30)
#		summary_html = safedecompress(summary_res) or ""
		soup = BeautifulSoup(summary_res, "html.parser")
		group_divs = soup.find_all('div', {'class': 'pointer'})
		if not group_divs:
			return []

		group_ids = []
		for div in group_divs:
			onclick = div.get('onclick','')
			m = re.search(r"getDetials\('(.+?)'\)", onclick)
			if m:
				group_ids.append(m.group(1))

		numbers_url = urljoin(baseurl, "portal/sms/received/getsms/number")
		sms_url = urljoin(BASE_URL, "portal/sms/received/getsms/number/sms")

		for group_id in group_ids:
			numbers_payload = {'start': from_date_str, 'end': to_date_str, 'range': group_id, '_token': csrftoken}
			numbers_res = scrap.post(numbers_url, data=numbers_payload, timeout=30)
#			numbers_html = safe_decompress(numbers_res) or ""
			nsoup = BeautifulSoup(numbers_res, "html.parser")
			number_divs = nsoup.select("div[onclick*='getDetialsNumber']")
			if not number_divs:
				continue
			phone_numbers = [div.text.strip() for div in number_divs]
			for phone_number in phone_numbers:
				sms_payload = {'start': from_date_str, 'end': to_date_str, 'Number': phone_number, 'Range': group_id, '_token': csrftoken}
				sms_res = scrap.post(sms_url, data=sms_payload, timeout=30)
#				sms_html = safe_decompress(sms_res) or ""
				ssoup = BeautifulSoup(sms_res, "html.parser")
				final_sms_cards = ssoup.find_all('div', class_='card-body')
				for card in final_sms_cards:
					sms_text_p = card.find('p', class_='mb-0')
					if sms_text_p:
						sms_text = sms_text_p.get_text(separator='\n').strip()
						date_str = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
						country_name_match = re.match(r'([a-zA-Z\s]+)', group_id)
						country_name = country_name_match.group(1).strip() if country_name_match else group_id.strip()
						service = "Unknown"
						lower_sms_text = sms_text.lower()
						for sname, keywords in SERVICE_KEYWORDS.items():
							if any(k in lower_sms_text for k in keywords):
								service = sname
								break
						code_match = re.search(r'(\d{3}-\d{3})', sms_text) or re.search(r'\b(\d{4,8})\b', sms_text)
						code = code_match.group(1) if code_match else "N/A"
						unique_id = sha1(f"{phone_number}|{sms_text}".encode()).hexdigest()
						flag = COUNTRY_FLAGS.get(country_name, "🏴‍☠️")
						messages.append({
							"id": unique_id, "time": date_str, "number": phone_number,
							"country": country_name, "flag": flag, "service": service,
							"code": code, "full_sms": sms_text
						})
						return messages
	except Exception as e:
		print("❌ blocking_fetch_sms error:", e)
		traceback.print_exc()
		return []

async def check_cookies_threaded(scrap):
	return await asyncio.to_thread(checkcookies, scraper)

async def fetch_sms_threaded(scrap, csrf_token):
	return await asyncio.to_thread(fetchsms, scrap, csrf_token)

async def checksms(context: ContextTypes.DEFAULT_TYPE):
	print(f"\n[{datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}] checking for new messages")
	try:
		scrap = cloudscrap()
		ok, text, session = await asyncio.to_thread(checkcookies, scrap)
		if not ok:
			print("cookies not authenticated or server returned challenge.")
			snippet = (text or "")[:1200].replace("\n", " ")
			print("response snippet (truncated):", snippet)
			return

		soup = BeautifulSoup(text or "", "html.parser")
		csrf = None
		meta = soup.find("meta", {"name":"csrf-token"})
		if meta and meta.get("content"):
			csrf = meta.get("content")
		else:
			id = soup.find("input", {"name":"_token"}) or soup.find("input", {"name":"csrf_token"})
			if id and id.get("value"):
				csrf = id.get("value")
		if not csrf:
			csrf = ""

		messages = await fetch_sms_threaded(session, csrf)
		if not messages:
			print("no new messages found.")
			return

		processid = loadprocessid()
		chatid = loadchatid()
		newfound = 0
		for msg in reversed(messages):
			if msg["id"] not in processid:
				newfound += 1
				print(f"new message from {msg['number']}. cending...")
				for cid in chatid:
					await send_telegram_message(context, cid, msg)
				saveprocessid(msg["id"])
				if new_found > 0:
					print(f"sent {newfound} new messages.")
	except Exception as e:
		print(e)
		traceback.print_exc()

def main():
	if not bot_token:
		print("set YOUR_BOT_TOKEN env var and restart.")
		return

	application = Application.builder().token(bot_token).build()
	application.add_handler(CommandHandler("start", start_command))
	application.add_handler(CommandHandler("add_chat", add_chat_command))
	application.add_handler(CommandHandler("remove_chat", remove_chat_command))
	application.add_handler(CommandHandler("list_chats", list_chats_command))

	job_queue = application.job_queue
	job_queue.run_repeating(checksms, interval=POLLING_INTERVAL_SECONDS, first=1)

	print("🚀 Bot started. Polling every", POLLING_INTERVAL_SECONDS, "seconds.")
	application.run_polling()

if __name__ == "__main__":
	main()
