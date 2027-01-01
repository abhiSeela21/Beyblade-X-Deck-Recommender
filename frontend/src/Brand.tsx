const capitalB = "M45 0H152Q158 0 162 4L173 15Q177 19 174 27L166 51Q164 58 147 66L155 75Q158 79 155 87L146 114Q144 120 139 124L126 133Q122 136 116 136H0L17 85H59L52 105H101Q107 105 109 100L113 88Q115 78 105 78H19L28 50H115Q124 50 127 43L130 34Q132 28 125 28H78L73 43H31Z"
const lowerE = "M42 33H114Q119 33 122 37L128 45Q131 49 128 57L119 85L105 96H40L38 103Q37 108 42 108H110L100 136H16Q11 136 8 132L2 125Q-2 120 1 112L21 51Q23 46 28 42L37 35Q39 33 42 33ZM48 73H88L93 61H57Q52 61 51 65Z"

export function Brand() {
  return (
    <h1 className="flex w-44 max-w-full items-center gap-[2%] sm:w-60">
      <span className="sr-only">BeyBuilder</span>
      <img src="/static/mark.svg" alt="" className="w-[16.5%]" />
      <svg viewBox="257 0 1123 228" className="w-[81.5%]" aria-hidden="true" fill="currentColor" fillRule="evenodd">
        <g transform="translate(257 48)">
          <path d={capitalB} />
          <path transform="translate(158)" d={lowerE} />
          <path d="M292 33H330L339 90L380 33H420L324 165Q318 173 307 173H262L276 144H295Q301 144 311 129Z" />
          <path transform="translate(395)" d={capitalB} />
          <path d="M575 35H610L588 100Q586 107 592 107H616Q622 107 624 101L645 35H680L652 119L633 136H563L549 120Z" />
          <path d="M703 1H739L731 27H695ZM692 35H728L695 136H660Z" />
          <path d="M752 2H788L745 136H709Z" />
          <path d="M876 2H912L872 123L855 136H778L764 120L787 49L807 34H866ZM815 62L802 102Q801 108 807 108H843L858 62Z" />
          <path transform="translate(887)" d={lowerE} />
          <path d="M1001 136L1030 49L1046 34H1067L1065 42Q1074 34 1082 34H1122L1109 62H1072Q1061 62 1057 72L1036 136Z" />
        </g>
      </svg>
    </h1>
  )
}
