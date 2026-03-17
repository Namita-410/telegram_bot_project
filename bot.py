import logging
import csv
import io
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from dotenv import load_dotenv
import os
import requests

load_dotenv()
TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')

GOOGLE_SHEET_CSV_URL = 'https://docs.google.com/spreadsheets/d/1JqIExmSn-_LbbmzLTO69ZaVwrqfwPzaY26LUiDdpGxI/export?format=csv'

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

def get_sheet_data():
    try:
        response = requests.get(GOOGLE_SHEET_CSV_URL)
        response.raise_for_status()
        csv_reader = csv.DictReader(io.StringIO(response.text))
        data = list(csv_reader)
        return data
    except Exception as error:
        logger.error(f'Error fetching sheet: {error}')
        return None

import re

def clean_currency(value):
    """Extract numbers using regex - handles encoding issues"""
    if not value:
        return 0.0
    
    # Convert to string
    value_str = str(value).strip()
    
    # Find all sequences of digits, commas, and decimal points
    # This pattern matches: 1,254.00 or 401.28 or 12 etc
    match = re.search(r'[\d,]+\.?\d*', value_str)
    
    if match:
        # Get the matched number and remove commas
        number_str = match.group().replace(',', '')
        try:
            return float(number_str)
        except ValueError:
            return 0.0
    
    return 0.0
def calculate_metrics(data):
    if not data or len(data) == 0:
        return None
    
    total_sales = 0
    total_profit = 0
    total_discount = 0
    total_orders = len(data)
    categories = {}
    regions = {}
    high_value_orders = 0
    
    for row in data:
        try:
            # Clean the currency values
            sales = clean_currency(row.get('Sales', '0'))
            profit = clean_currency(row.get('Profit', '0'))
            discount = clean_currency(row.get('Discount', '0'))
            category = row.get('Category', 'Unknown')
            region = row.get('Region', 'Unknown')
            high_value = row.get('High Value Order', 'No')
            
            total_sales += sales
            total_profit += profit
            total_discount += discount
            
            if 'High' in str(high_value):
                high_value_orders += 1
            
            # By Category
            if category not in categories:
                categories[category] = {'sales': 0, 'profit': 0, 'orders': 0}
            categories[category]['sales'] += sales
            categories[category]['profit'] += profit
            categories[category]['orders'] += 1
            
            # By Region
            if region not in regions:
                regions[region] = {'sales': 0, 'profit': 0, 'orders': 0}
            regions[region]['sales'] += sales
            regions[region]['profit'] += profit
            regions[region]['orders'] += 1
            
        except Exception as e:
            logger.error(f"Error processing row: {e}")
            continue
    
    avg_order_value = total_sales / total_orders if total_orders > 0 else 0
    profit_margin = (total_profit / total_sales * 100) if total_sales > 0 else 0
    
    return {
        'total_sales': f'{total_sales:,.2f}',
        'total_profit': f'{total_profit:,.2f}',
        'total_discount': f'{total_discount:,.2f}',
        'total_orders': total_orders,
        'avg_order_value': f'{avg_order_value:,.2f}',
        'profit_margin': f'{profit_margin:.1f}',
        'high_value_orders': high_value_orders,
        'categories': categories,
        'regions': regions
    }

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('📊 Business Analytics Bot\n\nUse /help for available commands')

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        '📋 Available Commands:\n\n'
        '/overview - Key metrics\n'
        '/categories - Sales by category\n'
        '/regions - Sales by region\n'
        '/topmetric - Top performer\n'
        '/highvalue - High value orders\n'
        '/refresh - Update data'
    )
    await update.message.reply_text(help_text)

async def overview(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('⏳ Loading data...')
    sheet_data = get_sheet_data()
    if not sheet_data:
        await update.message.reply_text('❌ Error loading data')
        return
    
    metrics = calculate_metrics(sheet_data)
    message = (
        '📊 Business Overview\n\n'
        f'Total Sales: ₹{metrics["total_sales"]}\n'
        f'Total Profit: ₹{metrics["total_profit"]}\n'
        f'Total Discount: ₹{metrics["total_discount"]}\n'
        f'Total Orders: {metrics["total_orders"]}\n'
        f'Avg Order Value: ₹{metrics["avg_order_value"]}\n'
        f'Profit Margin: {metrics["profit_margin"]}%\n'
        f'High Value Orders: {metrics["high_value_orders"]}'
    )
    await update.message.reply_text(message)

async def categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('⏳ Analyzing categories...')
    sheet_data = get_sheet_data()
    if not sheet_data:
        await update.message.reply_text('❌ Error loading data')
        return
    
    metrics = calculate_metrics(sheet_data)
    
    # Sort by sales
    sorted_cats = sorted(metrics['categories'].items(), key=lambda x: x[1]['sales'], reverse=True)
    
    message = '📦 Sales by Category (Top 10)\n\n'
    for idx, (cat, data) in enumerate(sorted_cats[:10], 1):
        message += (
            f'{idx}. {cat}\n'
            f'   Sales: ₹{data["sales"]:,.2f}\n'
            f'   Profit: ₹{data["profit"]:,.2f}\n'
            f'   Orders: {data["orders"]}\n\n'
        )
    await update.message.reply_text(message)

async def regions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('⏳ Analyzing regions...')
    sheet_data = get_sheet_data()
    if not sheet_data:
        await update.message.reply_text('❌ Error loading data')
        return
    
    metrics = calculate_metrics(sheet_data)
    
    # Sort by sales
    sorted_regs = sorted(metrics['regions'].items(), key=lambda x: x[1]['sales'], reverse=True)
    
    message = '🗺️ Sales by Region\n\n'
    for idx, (reg, data) in enumerate(sorted_regs, 1):
        message += (
            f'{idx}. {reg}\n'
            f'   Sales: ₹{data["sales"]:,.2f}\n'
            f'   Profit: ₹{data["profit"]:,.2f}\n'
            f'   Orders: {data["orders"]}\n\n'
        )
    await update.message.reply_text(message)

async def topmetric(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('⏳ Finding top performers...')
    sheet_data = get_sheet_data()
    if not sheet_data:
        await update.message.reply_text('❌ Error loading data')
        return
    
    metrics = calculate_metrics(sheet_data)
    
    top_cat = max(metrics['categories'].items(), key=lambda x: x[1]['sales'], default=(None, {}))
    top_reg = max(metrics['regions'].items(), key=lambda x: x[1]['sales'], default=(None, {}))
    
    message = '🏆 Top Performers\n\n'
    
    if top_cat[0]:
        message += f'Top Category: {top_cat[0]}\nSales: ₹{top_cat[1]["sales"]:,.2f}\nOrders: {top_cat[1]["orders"]}\n\n'
    
    if top_reg[0]:
        message += f'Top Region: {top_reg[0]}\nSales: ₹{top_reg[1]["sales"]:,.2f}\nOrders: {top_reg[1]["orders"]}'
    
    await update.message.reply_text(message)

async def highvalue(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('⏳ Analyzing high value orders...')
    sheet_data = get_sheet_data()
    if not sheet_data:
        await update.message.reply_text('❌ Error loading data')
        return
    
    metrics = calculate_metrics(sheet_data)
    hv_percentage = (metrics['high_value_orders'] / metrics['total_orders'] * 100) if metrics['total_orders'] > 0 else 0
    
    message = (
        '💎 High Value Orders\n\n'
        f'High Value Orders: {metrics["high_value_orders"]}\n'
        f'Total Orders: {metrics["total_orders"]}\n'
        f'Percentage: {hv_percentage:.1f}%'
    )
    await update.message.reply_text(message)

async def refresh(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('🔄 Refreshing...')
    sheet_data = get_sheet_data()
    if not sheet_data:
        await update.message.reply_text('❌ Error loading data')
        return
    
    metrics = calculate_metrics(sheet_data)
    message = (
        f'✅ Data refreshed!\n\n'
        f'Records: {len(sheet_data)}\n'
        f'Total Sales: ₹{metrics["total_sales"]}\n'
        f'Total Profit: ₹{metrics["total_profit"]}'
    )
    await update.message.reply_text(message)

async def error_handler(update, context):
    logger.error(msg="Exception while handling an update:", exc_info=context.error)

def main():
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("overview", overview))
    application.add_handler(CommandHandler("categories", categories))
    application.add_handler(CommandHandler("regions", regions))
    application.add_handler(CommandHandler("topmetric", topmetric))
    application.add_handler(CommandHandler("highvalue", highvalue))
    application.add_handler(CommandHandler("refresh", refresh))
    application.add_error_handler(error_handler)
    print('✅ Advanced Bot is running!')
    application.run_polling()

if __name__ == '__main__':
    main()