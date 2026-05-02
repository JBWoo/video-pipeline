import { staticFile } from "remotion";

let loaded = false;

export const ensureFonts = (): void => {
  if (loaded || typeof document === "undefined") return;
  loaded = true;

  const style = document.createElement("style");
  style.innerHTML = `
    @font-face {
      font-family: 'Pretendard';
      font-style: normal;
      font-weight: 45 920;
      font-display: block;
      src: url('${staticFile("fonts/Pretendard/PretendardVariable.woff2")}') format('woff2-variations');
    }
  `;
  document.head.appendChild(style);
};
