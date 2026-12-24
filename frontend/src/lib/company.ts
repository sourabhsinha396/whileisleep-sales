/** Who runs this site, for the legal pages. Set in the environment, see .env.example. */
export function company() {
  const name = process.env.COMPANY_NAME?.trim();
  const email = process.env.COMPANY_EMAIL?.trim();
  if (name && email)
    return {
      name,
      email,
      address: process.env.COMPANY_ADDRESS?.trim() ?? "",
      law: process.env.COMPANY_LAW?.trim() ?? "",
    };
  if (process.env.NODE_ENV === "production")
    throw new Error(
      "Set COMPANY_NAME and COMPANY_EMAIL. The legal pages say who runs the site.",
    );
  return {
    name: "Example Company",
    email: "hello@example.com",
    address: "",
    law: "",
  };
}
