const CODES =
  "AD AE AF AG AI AL AM AO AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BW BY BZ CA CD CF CG CH CI CK CL CM CN CO CR CU CV CW CY CZ DE DJ DK DM DO DZ EC EE EG ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GT GU GW GY HK HN HR HT HU ID IE IL IM IN IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SI SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TG TH TJ TL TM TN TO TR TT TV TW TZ UA UG US UY UZ VA VC VE VG VI VN VU WF WS XK YE YT ZA ZM ZW".split(
    " ",
  );

const names = new Intl.DisplayNames(["en"], { type: "region" });

export const countryName = (code: string) => names.of(code) ?? code;

/** Every code, by the name's alphabet. */
export const COUNTRIES = CODES.sort((a, b) =>
  countryName(a).localeCompare(countryName(b)),
);

// Without accents, so that "turkiye" finds "Türkiye".
const plain = (text: string) =>
  text.normalize("NFD").replace(/\p{M}/gu, "").trim().toLowerCase();

const ALSO: Record<string, string> = {
  AE: "uae",
  GB: "uk great britain england",
  TR: "turkey",
  US: "usa america",
};

/** Whether what they typed starts a word of its name, or is its code. */
export function isCountry(code: string, typed: string) {
  const query = plain(typed);
  return (
    code.toLowerCase() === query ||
    ` ${plain(countryName(code))} ${ALSO[code] ?? ""}`.includes(` ${query}`)
  );
}
