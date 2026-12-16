with open(r"C:\Users\Dell\New project folder\src\pages\IndustryConnectPage.tsx", "r", encoding="utf-8") as f:
    content = f.read()

# Replace the fragment closing tag with div
old = """                    </div>
                  )}
                </></
              )}
            <"""

new = """                    </div>
                  )}
                </div>
              )}
            <"""

if old in content:
    content = content.replace(old, new)
    print("Fixed fragment closing")
else:
    print("Pattern not found")
    # Try alternative
    idx = content.find('                </>')
    if idx >= 0:
        start = max(0, idx - 50)
        print(repr(content[start:idx+50]))

with open(r"C:\Users\Dell\New project folder\src\pages\IndustryConnectPage.tsx", "w", encoding="utf-8") as f:
    f.write(content)