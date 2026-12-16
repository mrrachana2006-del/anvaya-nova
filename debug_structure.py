with open(r"C:\Users\Dell\New project folder\src\pages\IndustryConnectPage.tsx", "r", encoding="utf-8") as f:
    content = f.read()

# Find the match tab
idx = content.find('tab === \'match\'')
if idx >= 0:
    print('Found match tab at:', idx)
    print(content[idx:idx+300])

# Find the SectionCard that follows
idx2 = content.find('<SectionCard', idx)
if idx2 >= 0:
    print('\nSectionCard at:', idx2)
    print(content[idx2:idx2+200])

# Find the closing </SectionCard> for this block
idx3 = content.find('</SectionCard>', idx2)
if idx3 >= 0:
    print('\nClosing at:', idx3)
    print(content[max(0, idx3-100):idx3+20])
