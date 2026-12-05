# Lviv Power Outage Telegram Bot (Група 2.1)

Безкоштовний Telegram-бот на базі **GitHub Actions**, який кожні 15 хвилин перевіряє офіційний графік відключень Львівобленерго (`poweron.loe.lviv.ua`) для **Групи 2.1** (на сьогодні та на завтра) і надсилає приватне повідомлення у Telegram **лише тоді, коли графік змінився**.

---

## Крок 1. Створіть Telegram-бота та отримайте токен

1. Відкрийте Telegram і знайдіть офіційного бота **[@BotFather](https://t.me/BotFather)**.
2. Надішліть команду `/newbot`.
3. Введіть назву бота (наприклад: `Lviv Power 2.1`) і username (обов’язково має закінчуватися на `bot`, наприклад `my_lviv_power_21_bot`).
4. `@BotFather` видасть вам **HTTP API Token** (виглядає приблизно так: `1234567890:AAH...`). Збережіть його.
5. **Обов’язково** перейдіть за посиланням на вашого нового бота і натисніть **Start** (`/start`) — інакше бот не зможе першим написати вам у приватний чат.

## Крок 2. Дізнайтеся свій `TELEGRAM_CHAT_ID`

1. У Telegram знайдіть бота **[@userinfobot](https://t.me/userinfobot)** (або [@getmyid_bot](https://t.me/getmyid_bot)).
2. Натисніть **Start** — бот одразу відповість вашим числовим **Id** (наприклад, `123456789`). Це і є ваш `TELEGRAM_CHAT_ID`.

## Крок 3. Завантажте папку на GitHub

1. Створіть новий репозиторій на [github.com](https://github.com/new) (наприклад, `lviv-power-bot`).
   > Рекомендується **Public** (тоді GitHub Actions повністю безлімітний) або **Private** (2000 безкоштовних хвилин/місяць — на 15-хвилинний інтервал цього вистачає з запасом).
   > **Важливо:** Ніколи не записуйте токен бота прямо в код — для цього є GitHub Secrets!
2. Завантажте всі файли з папки `lviv-power-bot` у репозиторій (разом із прихованою папкою `.github/workflows/check.yml`!).
   Найзручніше через термінал у папці `lviv-power-bot`:
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   git branch -M main
   git remote add origin https://github.com/ВАШ_ЮЗЕРНЕЙМ/lviv-power-bot.git
   git push -u origin main
   ```

## Крок 4. Додайте секрети в GitHub

1. Відкрийте ваш репозиторій на GitHub → вкладка **Settings**.
2. У лівому меню: **Secrets and variables** → **Actions**.
3. Натисніть **New repository secret** і додайте два секрети:
   * Name: `TELEGRAM_BOT_TOKEN` → Value: ваш токен від `@BotFather`
   * Name: `TELEGRAM_CHAT_ID` → Value: ваш числовий ID з `@userinfobot`

## Крок 5. Запустіть першу перевірку вручну

1. Перейдіть у вкладку **Actions** у репозиторії.
2. Оберіть workflow **Check Lviv Power Schedule**.
3. Натисніть **Run workflow** → **Run workflow**.
4. За ~10 секунд вам прийде перше повідомлення в Telegram з актуальним графіком для Групи 2.1, а бот збереже стан у `state.json`. Далі він працюватиме автоматично кожні 15 хвилин.

---

### Як змінити групу?
У файлі `.github/workflows/check.yml` змініть `POWER_GROUP: "2.1"` на потрібну (наприклад, `"1.2"`).
