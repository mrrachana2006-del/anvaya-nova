import sqlite3

conn = sqlite3.connect(r'C:\Users\Dell\AppData\Local\Temp\opencode\anvaya-demo\anvaya_demo.db')
cursor = conn.cursor()

# Karnataka districts
cursor.execute('SELECT DISTINCT district FROM market_records WHERE state="Karnataka" ORDER BY district')
karnataka_districts = [r[0] for r in cursor.fetchall()]
print(f'Karnataka districts ({len(karnataka_districts)}): {karnataka_districts}')

# Karnataka commodities
cursor.execute('SELECT DISTINCT commodity FROM market_records WHERE state="Karnataka" ORDER BY commodity')
karnataka_commodities = [r[0] for r in cursor.fetchall()]
print(f'Karnataka commodities ({len(karnataka_commodities)}): {karnataka_commodities}')

# All 27 Karnataka districts
all_karnataka_districts = [
    'Bagalkot', 'Belagavi', 'Bellary', 'Bengaluru', 'Bengaluru Rural', 'Bengaluru South',
    'Bidar', 'Chamarajanagar', 'Chikkaballapur', 'Chikkamagaluru', 'Chitradurga',
    'Dakshina Kannada', 'Davangere', 'Dharwad', 'Gadag', 'Haveri', 'Kalaburagi',
    'Kolar', 'Koppal', 'Mandya', 'Mysuru', 'Raichur', 'Shivamogga', 'Udupi',
    'Uttara Kannada', 'Vijayanagara', 'Vijayapura'
]

print('Missing districts in data:')
for d in all_karnataka_districts:
    if d not in karnataka_districts:
        print(f'  {d}')

# 11 ANVAYA NOVA crops
anova_crops = ['Wheat', 'Rice', 'Maize', 'Ragi', 'Tomato', 'Potato', 'Onion', 'Ginger', 'Mango', 'Banana', 'Apple']
print('\nANVAYA NOVA crops coverage in Karnataka:')
for crop in anova_crops:
    if crop in karnataka_commodities:
        print(f'  {crop}: PRESENT')
    else:
        print(f'  {crop}: MISSING')

# District-crop matrix for Karnataka
print('\nKarnataka district-crop matrix:')
for district in sorted(karnataka_districts):
    cursor.execute('SELECT commodity, COUNT(*) FROM market_records WHERE state="Karnataka" AND district=? GROUP BY commodity', (district,))
    crops = cursor.fetchall()
    print(f'  {district}: {dict(crops)}')

conn.close()