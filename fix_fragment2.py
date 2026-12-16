with open(r"C:\Users\Dell\New project folder\src\pages\IndustryConnectPage.tsx", "r", encoding="utf-8") as f:
    content = f.read()

# The exact pattern with correct whitespace
old = """                    </div>
                  )}
                </></
              )}
            <"""

# Also try without the leading spaces for the </> line
old2 = """                  )}
                </></
              )}
            <"""

# More precise: find </> with exactly 16 spaces before it
import re
# Pattern: 16 spaces, </>, newline, 14 spaces, )}, newline, 12 spaces, )}, newline, 10 spaces, <
pattern = r'(\s{16})</>(\s{14}\)})'
replacement = r'\1</div>\2'
content = re.sub(pattern, replacement, content)
print("Replaced via regex")

with open(r"C:\Users\Dell\New project folder\src\pages\IndustryConnectPage.tsx", "w", encoding="utf-8") as f:
    f.write(content)
print("Done")