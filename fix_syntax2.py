with open(r"C:\Users\Dell\New project folder\src\pages\IndustryConnectPage.tsx", "r", encoding="utf-8") as f:
    content = f.read()

# Find the exact position
idx = content.find('enquiryAction.enquiry && <div className="rounded-xl bg')
print('Found at:', idx)
if idx >= 0:
    # Get 400 chars from there
    snippet = content[idx:idx+400]
    print("Snippet:")
    print(snippet)
    print("---")

    # Now replace it
    old = snippet[:350]  # The problematic part
    new = """            {enquiryAction.enquiry && (
              <div className="rounded-xl bg-[#F7FBF8] p-3 text-[11px] text-[#3D6450]">
                <p>
                  <span className="font-bold">
                    {role === 'farmer' ? 'Industry:' : 'Farmer:'}
                  </span>{' '}
                  {role === 'farmer'
                    ? enquiryAction.enquiry.industry_name
                    : enquiryAction.enquiry.farmer_name ?? 'Farmer' +
                      (enquiryAction.enquiry.farmer_code
                        ? ' · ' + enquiryAction.enquiry.farmer_code
                        : '')}
                </p>
                <p>
                  <span className="font-bold">Listing:</span> {enquiryAction.enquiry.listing_code}
                </p>
                {enquiryAction.enquiry.last_response && (
                  <p>
                    <span className="font-bold">Last industry response:</span>{' '}
                    {enquiryAction.enquiry.last_response}
                  </p>
                )}
              </div>
            )}"""

    if old in content:
        content = content.replace(old, new)
        print("Replaced successfully")
        with open(r"C:\Users\Dell\New project folder\src\pages\IndustryConnectPage.tsx", "w", encoding="utf-8") as f:
            f.write(content)
        print("File written")
    else:
        print("Old text not found exactly")
