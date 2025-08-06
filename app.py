from flask import Flask, render_template, request, jsonify
import pandas as pd
import yfinance as yf

app = Flask(__name__)

# Load Excel data
stocks_df = pd.read_excel("mystocks.xlsx", sheet_name="Stocks")
categories_df = pd.read_excel("mystocks.xlsx", sheet_name="Categories")

# Get list of unique categories (skip "All stock" column)
categories = categories_df.columns[1:]


@app.route('/')
def index():
    return render_template("index.html", categories=categories)


@app.route('/category', methods=['POST'])
def category():
    selected = request.json['category']

    # Get tickers for selected category
    # tickers = stocks_df['Ticker'].tolist()

    # Filter from Stocks sheet
    # filtered = stocks_df['Ticker'].isin(tickers)
    filtered = categories_df[selected].dropna().tolist()
    # filtered = pd.DataFrame(filtered)


    result = []
    total_invested = 0
    total_current = 0

    for _, row in stocks_df.iterrows():
        ticker = row['Ticker']
        if ticker not in filtered:
            continue
        avg_price = row['Average price']
        amount = row['stocks']

        invested = avg_price * amount
        try:
            current_price = yf.Ticker(ticker).history(period='1d')['Close'].iloc[-1]
        except:
            current_price = 0

        current_value = current_price * amount
        gain = ((current_value - invested) / invested * 100) if invested else 0

        result.append({
            "ticker": ticker,
            "avg_price": round(avg_price, 2),
            "live_price": round(current_price, 2),
            "invested": round(invested, 2),
            "current": round(current_value, 2),
            "gain": round(gain, 2)
        })

        total_invested += invested
        total_current += current_value

    total_gain = ((total_current - total_invested) / total_invested * 100) if total_invested else 0

    return jsonify({
        "stocks": result,
        "total_invested": round(total_invested, 2),
        "current_value": round(total_current, 2),
        "total_gain": round(total_gain, 2)
    })

@app.route('/category_history', methods=['POST'])
def category_history():
    import datetime

    payload = request.json
    selected = payload['category']
    period = payload['range']  # e.g., '1d', '1mo', '3mo', 'ytd', '1y', '5y'

    # Get tickers from selected category
    tickers = categories_df[selected].dropna().tolist()

    # Subset portfolio
    filtered_stocks = stocks_df[stocks_df['Ticker'].isin(tickers)]

    # Determine start date (if needed for ytd/5y)
    today = datetime.date.today()
    if period == 'ytd':
        start = f"{today.year}-01-01"
        end = today.strftime('%Y-%m-%d')
    elif period == '5y':
        start = (today - datetime.timedelta(days=365 * 5)).strftime('%Y-%m-%d')
        end = today.strftime('%Y-%m-%d')
        period = None  # for yfinance
    else:
        start = None
        end = None

    combined = pd.DataFrame()

    for _, row in filtered_stocks.iterrows():
        ticker = row['Ticker']
        amount = row['stocks']

        try:
            if period:
                hist = yf.Ticker(ticker).history(period=period)
            else:
                hist = yf.Ticker(ticker).history(start=start, end=end)
        except:
            continue

        if hist.empty:
            continue

        weighted = hist['Close'] * amount
        combined = pd.concat([combined, weighted.rename(ticker)], axis=1)

    if combined.empty:
        return jsonify({"error": "No data"})

    # Sum across all tickers = ETF value over time
    combined['Total'] = combined.sum(axis=1)
    combined = combined.reset_index()  # convert datetime index to column

    # Format for JSON
    history = [
        {"date": d.strftime('%Y-%m-%d'), "value": round(v, 2)}
        for d, v in zip(combined['Date'], combined['Total'])
    ]

    return jsonify({"history": history})


if __name__ == '__main__':
    from os import environ
    app.run(debug=False, host='0.0.0.0', port=int(environ.get("PORT", 5000)))
