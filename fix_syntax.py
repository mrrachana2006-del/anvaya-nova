# Read the file
with open(r"C:\Users\Dell\New project folder\src\pages\IndustryConnectPage.tsx", "r", encoding="utf-8") as f:
    content = f.read()

# Fix the remaining template literal issues
old1 = """            {enquiryAction.enquiry && <div className="rounded-xl bg-[#F7FBF8] p-3 text-[11px] text-[#3D6450]"><p><span className="font-bold">{role === 'farmer' ? 'Industry:' : 'Farmer:'}</span> {role === 'farmer' ? enquiryAction.enquiry.industry_name : `${enquiryAction.enquiry.farmer_name ?? 'Farmer'}{enquiryAction.enquiry.farmer_code ? ` · ${enquiryAction.enquiry.farmer_code}` : ''}`}</p><p><span className="font-bold">Listing:</span> {enquiryAction.enquiry.listing_code}</p>{enquiryAction.enquiry.last_response && <p><span className="font-bold">Last industry response:</span> {enquiryAction.enquiry.last_response}</p>}</div>}"""

new1 = """            {enquiryAction.enquiry && (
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

if old1 in content:
    content = content.replace(old1, new1)
    print("Fixed first occurrence")
else:
    print("First occurrence not found")

# Also fix the subtitle template literal
old2 = """subtitle={enquiryAction?.enquiry ? `${enquiryAction.enquiry.enquiry_code} · {enquiryStatusLabel(enquiryAction.enquiry.status)}` : enquiryAction?.industryName}"""

new2 = """subtitle={enquiryAction?.enquiry ? enquiryAction.enquiry.enquiry_code + ' · ' + enquiryStatusLabel(enquiryAction.enquiry.status) : enquiryAction?.industryName}"""

if old2 in content:
    content = content.replace(old2, new2)
    print("Fixed subtitle template literal")

# Write back
with open(r"C:\Users\Dell\New project folder\src\pages\IndustryConnectPage.tsx", "w", encoding="utf-8") as f:
    f.write(content)
print("Done")
