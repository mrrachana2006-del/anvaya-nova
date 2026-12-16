import sqlite3
from datetime import datetime, timedelta

conn = sqlite3.connect(r'C:\Users\Dell\AppData\Local\Temp\opencode\anvaya-demo\anvaya_demo.db')
cursor = conn.cursor()

# 1. Total number of market price records
cursor.execute('SELECT COUNT(*) FROM market_records')
total = cursor.fetchone()[0]
print(f'1. Total records: {total}')

# 2. All available states
cursor.execute('SELECT DISTINCT state FROM market_records ORDER BY state')
states = [r[0] for r in cursor.fetchall()]
print(f'2. States ({len(states)}): {states}')

# 3. All available districts
cursor.execute('SELECT DISTINCT district FROM market_records ORDER BY district')
districts = [r[0] for r in cursor.fetchall()]
print(f'3. Districts ({len(districts)}): {districts}')

# 4. All available APMC markets
cursor.execute('SELECT DISTINCT market FROM market_records ORDER BY market')
markets = [r[0] for r in cursor.fetchall()]
print(f'4. Markets ({len(markets)}): {markets[:50]}... (truncated)')

# 5. All available commodities
cursor.execute('SELECT DISTINCT commodity FROM market_records ORDER BY commodity')
commodities = [r[0] for r in cursor.fetchall()]
print(f'5. Commodities ({len(commodities)}): {commodities}')

# 6. Number of records for each crop (commodity)
cursor.execute('SELECT commodity, COUNT(*) FROM market_records GROUP BY commodity ORDER BY COUNT(*) DESC')
print('\n6. Records per commodity:')
for row in cursor.fetchall():
    print(f'  {row[0]}: {row[1]}')

# 7. Number of records for each district
cursor.execute('SELECT district, COUNT(*) FROM market_records GROUP BY district ORDER BY COUNT(*) DESC')
print('\n7. Records per district (top 30):')
for row in cursor.fetchall()[:30]:
    print(f'  {row[0]}: {row[1]}')

# 8. District-wise and crop-wise coverage matrix (all)
cursor.execute('SELECT state, district, commodity, COUNT(*) FROM market_records GROUP BY state, district, commodity ORDER BY state, district, commodity')
print('\n8. State-District-Commodity matrix:')
current_state = None
current_district = None
for row in cursor.fetchall():
    if row[0] != current_state:
        current_state = row[0]
        print(f'\n{current_state}:')
    if row[1] != current_district:
        current_district = row[1]
        print(f'  {current_district}:')
    print(f'    {row[2]}: {row[3]}')

# 9. Latest available market price date
cursor.execute('SELECT MAX(arrival_date) FROM market_records')
latest = cursor.fetchone()[0]
print(f'\n9. Latest arrival_date: {latest}')

# 10. Records from last 7, 30, 90 days (from 2026-12-14)
cursor.execute('SELECT arrival_date FROM market_records')
dates = cursor.fetchall()

def parse_date(d):
    for fmt in ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y', '%d/%m/%y'):
        try:
            return datetime.strptime(d.strip(), fmt).date()
        except:
            pass
    return None

latest_dt = datetime(2026, 12, 14).date()
cutoff_7 = latest_dt - timedelta(days=7)
cutoff_30 = latest_dt - timedelta(days=30)
cutoff_90 = latest_dt - timedelta(days=90)

count_7 = count_30 = count_90 = 0
dates_in_data = set()

for r in dates:
    d = parse_date(r[0])
    if d:
        dates_in_data.add(d)
        if d >= cutoff_7:
            count_7 += 1
        if d >= cutoff_30:
            count_30 += 1
        if d >= cutoff_90:
            count_90 += 1

print(f'10. Records in last 7 days: {count_7}')
print(f'    Records in last 30 days: {count_30}')
print(f'    Records in last 90 days: {count_90}')
print(f'    Unique observation dates: {len(dates_in_data)}')
print(f'    Date range: {min(dates_in_data)} to {max(dates_in_data)}')
print(f'    Observation dates: {sorted(dates_in_data)}')

# 11. Missing districts and missing crop combinations for Karnataka
all_karnataka_districts = [
    'Bagalkot', 'Belagavi', 'Bellary', 'Bengaluru', 'Bengaluru Rural', 'Bengaluru South',
    'Bidar', 'Chamarajanagar', 'Chikkaballapur', 'Chikkamagaluru', 'Chitradurga',
    'Dakshina Kannada', 'Davangere', 'Dharwad', 'Gadag', 'Haveri', 'Kalaburagi',
    'Kolar', 'Koppal', 'Mandya', 'Mysuru', 'Raichur', 'Shivamogga', 'Udupi',
    'Uttara Kannada', 'Vijayanagara', 'Vijayapura'
]

anova_crops = ['Wheat', 'Rice', 'Maize', 'Ragi', 'Tomato', 'Potato', 'Onion', 'Ginger', 'Mango', 'Banana', 'Apple']

# Check which district-crop combinations exist in Karnataka
cursor.execute('SELECT district, commodity FROM market_records WHERE state="Karnataka"')
existing_pairs = set()
for r in cursor.fetchall():
    existing_pairs.add((r[0], r[1]))

print('\n11. Missing district-crop combinations for Karnataka (ANVAYA NOVA crops):')
missing_count = 0
for d in all_karnataka_districts:
    for c in anova_crops:
        # Map ANVAYA crop names to Agmarknet commodity names
        agmarknet_name = c
        if c == 'Ragi':
            agmarknet_name = 'Ragi(Finger Millet)'
        elif c == 'Ginger':
            agmarknet_name = 'Ginger(Green)'
        elif c == 'Banana':
            # Check both
            pass
        
        if (d, agmarknet_name) not in existing_pairs:
            missing_count += 1
            print(f'  {d} / {c}: MISSING')

print(f'Total missing district-crop combinations: {missing_count}')

# 12. Duplicate records and invalid prices
# Duplicates: same state, district, market, commodity, variety, arrival_date
cursor.execute('''
    SELECT state, district, market, commodity, variety, arrival_date, COUNT(*) as cnt
    FROM market_records
    GROUP BY state, district, market, commodity, variety, arrival_date
    HAVING COUNT(*) > 1
''')
duplicates = cursor.fetchall()
print(f'\n12. Duplicate records (by state,district,market,commodity,variety,arrival_date): {len(duplicates)} groups')
for d in duplicates[:10]:
    print(f'  {d}')

# Invalid prices: modal_price <= 0 or min_price > modal_price or max_price < modal_price
cursor.execute('SELECT COUNT(*) FROM market_records WHERE modal_price <= 0')
invalid_modal = cursor.fetchone()[0]
print(f'  Records with modal_price <= 0: {invalid_modal}')

cursor.execute('SELECT COUNT(*) FROM market_records WHERE min_price > modal_price AND min_price > 0')
min_above_modal = cursor.fetchone()[0]
print(f'  Records with min_price > modal_price: {min_above_modal}')

cursor.execute('SELECT COUNT(*) FROM market_records WHERE max_price < modal_price AND max_price > 0')
max_below_modal = cursor.fetchone()[0]
print(f'  Records with max_price < modal_price: {max_below_modal}')

# 13. Original source and data freshness
cursor.execute('SELECT DISTINCT source_name, source_url, provenance_type, verification_status FROM market_records')
sources = cursor.fetchall()
print('\n13. Source metadata:')
for s in sources:
    print(f'  source_name: {s[0]}')
    print(f'  source_url: {s[1]}')
    print(f'  provenance_type: {s[2]}')
    print(f'  verification_status: {s[3]}')

# Check source_metadata file
import json
with open(r'C:\Users\Dell\New project folder\data\market\source_metadata.json', 'r') as f:
    meta = json.load(f)
print(f'\n  Source metadata file: {json.dumps(meta, indent=4)}')

# Data freshness - latest ingestion run
cursor.execute('SELECT * FROM market_ingestion_runs ORDER BY id DESC LIMIT 5')
runs = cursor.fetchall()
print('\n  Recent ingestion runs:')
for r in runs:
    print(f'  {r}')

conn.close()