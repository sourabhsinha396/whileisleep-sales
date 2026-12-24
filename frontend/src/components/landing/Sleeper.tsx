import "./sleeper.css";

/**
 * Someone asleep in a moonlit room while their phone lights up: a question comes in, an answer goes out, nobody
 * wakes. Around their head, the places looked through overnight get ticked off: email, Reddit, YouTube.
 * Second on the homepage, with slow rings breathing out behind it. CSS only, no script; the drawing and its credits live in sleeper.css.
 */
/** The rings, innermost first: ring n sits n steps out from the middle of the scene. */
const RINGS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];

/** What gets checked overnight, left to right over the head. Icons only: the ticks tell the story. */
const CHECKED = [
  {
    name: "email",
    icon: (
      <>
        <rect x="2" y="5" width="20" height="14" rx="3" fill="#2f5be6" />
        <path
          d="M5.5 9l6.5 4.6L18.5 9"
          fill="none"
          stroke="#fff"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </>
    ),
  },
  {
    name: "reddit",
    icon: (
      <>
        <circle cx="12" cy="12" r="11" fill="#ff4500" />
        <path
          d="M12 9.5l1-4.2 3.2.8"
          fill="none"
          stroke="#fff"
          strokeWidth="1.1"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <g fill="#fff">
          <circle cx="16.8" cy="6.2" r="1.4" />
          <circle cx="5.6" cy="11.8" r="1.8" />
          <circle cx="18.4" cy="11.8" r="1.8" />
          <ellipse cx="12" cy="13.8" rx="6.6" ry="4.7" />
        </g>
        <g fill="#ff4500">
          <circle cx="9.5" cy="12.9" r="1.2" />
          <circle cx="14.5" cy="12.9" r="1.2" />
        </g>
        <path
          d="M9.4 15.8c1.5 1.1 3.7 1.1 5.2 0"
          fill="none"
          stroke="#ff4500"
          strokeWidth="1"
          strokeLinecap="round"
        />
      </>
    ),
  },
  {
    name: "youtube",
    icon: (
      <>
        <rect x="1" y="4.5" width="22" height="15" rx="4.2" fill="#f00" />
        <path d="M9.8 8.7v6.6l5.7-3.3z" fill="#fff" />
      </>
    ),
  },
];

export function Sleeper() {
  const light = <span className="sl-light" />;
  return (
    <div
      className="sl-wrap"
      role="img"
      aria-label="A person asleep at night while email, Reddit and YouTube get checked for them"
    >
      <span className="sl-ripple" aria-hidden>
        {RINGS.map((i) => (
          <span key={i} style={{ "--i": i } as React.CSSProperties} />
        ))}
      </span>
      <div className="sl-frame">
        <div className="sl-stage">
          <div className="sl-floor-lights">
            <span className="sl-light">
              <span className="sl-cat">
                <span className="sl-cat-head" />
              </span>
            </span>
            {light}
          </div>
          <div className="sl-desk sl-desk-right">
            <div className="sl-desk-shadow">{light}</div>
          </div>
          <div className="sl-bed">
            <div className="sl-bed-shadow">
              {light}
              {light}
            </div>
            <div className="sl-bed-head" />
            <div className="sl-cloth">
              {light}
              {light}
              <div className="sl-under">
                <span className="sl-under-head" />
                <span className="sl-under-neck" />
              </div>
              <div className="sl-pillow">
                {light}
                <div className="sl-pillow-shadows">
                  <span className="sl-pillow-ear" />
                  <span className="sl-pillow-head" />
                </div>
              </div>
              <div className="sl-boy">
                <span className="sl-shoulder" />
                <span className="sl-neck" />
                <span className="sl-ears" />
                <div className="sl-head">
                  <span className="sl-nose" />
                  <span className="sl-eyebrows">
                    <span className="sl-eyebrow" />
                    <span className="sl-eyebrow" />
                  </span>
                  <span className="sl-eyes" />
                  <span className="sl-mouth" />
                </div>
                <div className="sl-hair">
                  <span />
                  <span className="sl-keen" />
                  <span className="sl-keen" />
                  <span className="sl-keen" />
                  <span className="sl-keen" />
                  <span className="sl-keen" />
                  <span />
                  <span />
                </div>
              </div>
            </div>
            <div className="sl-quilt">
              <div className="sl-quilt-top">
                {light}
                {light}
                {light}
                {light}
              </div>
              <div className="sl-quilt-bottom">
                {light}
                {light}
              </div>
            </div>
          </div>
          <div className="sl-shoes">
            <span className="sl-shoe" />
            <span className="sl-shoe" />
          </div>
          <div className="sl-desk sl-desk-left">
            <div className="sl-lamp">
              <span className="sl-bulb" />
            </div>
            <span className="sl-phone" />
          </div>
          <div aria-hidden>
            {CHECKED.map(({ name, icon }) => (
              <span key={name} className={`sl-checked sl-checked-${name}`}>
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  {icon}
                </svg>
                <span className="sl-check">
                  <svg viewBox="0 0 26 26" aria-hidden="true">
                    <path
                      d="M6 13.5l4.6 4.6L20 8.5"
                      fill="none"
                      stroke="#fff"
                      strokeWidth="4"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </span>
              </span>
            ))}
          </div>
          <div className="sl-chat" aria-hidden>
            <span className="sl-bubble sl-ask">
              <i />
              <i />
              <i />
            </span>
            <span className="sl-bubble sl-reply">
              <svg viewBox="0 0 26 26" aria-hidden="true">
                <path
                  d="M6 13.5l4.6 4.6L20 8.5"
                  fill="none"
                  stroke="#fff"
                  strokeWidth="3"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
