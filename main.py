from dotenv import load_dotenv
import os
from google import genai
from datetime import datetime, timedelta
import json
import telebot


def get_gen_ai_pr_scrapping_response():
    api_key = os.getenv("GOOGLE_API_KEY")
    client = genai.Client(api_key=api_key)

    today = datetime.today()
    today_formatted = today.strftime('%Y-%m-%d')
    yesterday = (datetime.today() - timedelta(days=1))
    yesterday_formatted = yesterday.strftime('%Y-%m-%d')

    grounding_tool = genai.types.Tool(
        google_search=genai.types.GoogleSearch()
    )

    config = genai.types.GenerateContentConfig(
        system_instruction=f"Today's date is {today_formatted}. Use this for all time-sensitive queries." \
            "When using the Google Search tool, prioritize recent articles from reliable sources." \
            "For articles, ensure they were published within the last 3 days." \
            "Respond only in JSON format as specified in the user prompt without any formatting or new line characters",
        temperature=0.0,
        tools=[grounding_tool]
    )

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents="Hey, imagine you are a PR & Communications expert who has a blog were you write about recent news and researches in PR and Marketing." \
        f"Find a 10 most interesting recent researches and studies about PR and Marketing for yesterday {yesterday_formatted} in English language for US, Europe and Global markets" \
        "and create a JSON, each object should contain next fields: "\
        "{'title': 'Title of an article', 'published_date': 'Date of publishing', 'address': 'Article's URL', 'summary': 'Short one sentence summary' }" \
        "Make sure the articles are from reliable sources (like prnewswire, teamtala, etc.) and were published no longer that 3 days ago." \
        "Share the JSON string result only, without any additional text or formatting. ",
        config=config
    )

    response_text = response.text.replace("\n", '').replace("```", "").replace("json", "").strip()
    parsed_response = json.loads(response_text)
    chunks = response.candidates[0].grounding_metadata.grounding_chunks if response.candidates[0].grounding_metadata else []
    for rank, item in enumerate(parsed_response, start=0):
        if chunks and len(chunks) > rank:
            chunk = chunks[rank]
            if chunk.web:
                item['uri'] = chunk.web.uri

    return parsed_response

def send_daily_articles(articles):
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN")
    my_chat_id = os.getenv("TELEGRAM_CHAT_ID")
    bot = telebot.TeleBot(telegram_token)

    text = "<b>📅 Ежедневная подборка статей</b>\n\n"

    # Создаем клавиатуру
    markup = telebot.types.InlineKeyboardMarkup()

    for i, art in enumerate(articles, 1):
        text += f"{i}. <b>{art['title']}</b>\n опубликовано {art['published_date']}\n <i>{art['summary']}</i>\n\n"
        # Добавляем кнопку для каждой статьи
        button = telebot.types.InlineKeyboardButton(text=f"Читать №{i}", url=art['address'])
        markup.add(button)

        if art.get('uri'):
            uri_button = telebot.types.InlineKeyboardButton(text=f"Источник №{i}", url=art['uri'])
            markup.add(uri_button)

    # Отправка сообщения
    try:
        bot.send_message(my_chat_id, text, parse_mode="HTML", reply_markup=markup)
        print("Сообщение успешно отправлено!")
    except Exception as e:
        print(f"Ошибка при отправке: {e}")

def main():
    load_dotenv()

    articles = get_gen_ai_pr_scrapping_response()

    send_daily_articles(articles)

if __name__ == "__main__":
    main()