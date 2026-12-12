// Icon artwork supplied in the Figma reference ZIP.
export function Icon({ name, size = 20 }) {
  const paths = {
    arrow: "M5 12h14m-5-5 5 5-5 5",
    cart: "M3 3h2l3 12h10l3-9H6M9 20h.01M18 20h.01",
    search: "m21 21-5-5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0",
    sun: "M12 3v2m0 14v2M3 12h2m14 0h2M5.6 5.6 7 7m10 10 1.4 1.4M5.6 18.4 7 17m10-10 1.4-1.4M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0",
    user: "M20 21v-2a7 7 0 0 0-14 0v2M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0",
    cpu: "M7 7h10v10H7zM9 3v4m6-4v4M9 17v4m6-4v4M3 9h4m-4 6h4m10-6h4m-4 6h4M10 10h4v4h-4z",
    gpu: "M3 6h18v12H3zM3 18v3m4-3v3m4-3v3M12 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0m3-3h3m-3 3h3m-3 3h3",
    ram: "M3 7h18v10H3zM6 10v4m4-4v4m4-4v4m4-4v4M5 17v3m4-3v3m4-3v3m4-3v3",
    board: "M4 3h16v18H4zM7 6h6v6H7zM16 6v9M7 16h6m-6 2h6",
    ssd: "M4 6h16v12H4zM7 9h7v6H7zM17 9v6M5 18v2m4-2v2m4-2v2m4-2v2",
    power:
      "M4 5h16v14H4zM15 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0m2-3h1m-1 3h1m-1 3h1",
    case: "M6 2h12v20H6zM9 5h6M9 8h6M12 15h.01M9 19h6",
    fan: "M3 3h18v18H3zM12 8c-7-6-8 5-2 6m2-6c6-7 8 4 2 6m-4 0c-5 7 7 8 4 0M14 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0",
    check: "m5 12 4 4L19 6",
    spark:
      "m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5zM20 2v4m-2-2h4",
    close: "m6 6 12 12M6 18 18 6",
    menu: "M4 6h16M4 12h16M4 18h16",
    shield: "m12 3 9 4v5c0 5-9 9-9 9s-9-4-9-9V7zM8 12l3 3 5-5",
    truck:
      "M3 5h12v12H3zM15 9h4l3 4v4h-7M8 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0m12 0a2 2 0 1 1-4 0 2 2 0 0 1 4 0",
    headset:
      "M4 14v-3a8 8 0 0 1 16 0v3M4 12H2v7h4v-7zm16 0h2v7h-4v-7zM18 19v2h-6",
  };
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name]} />
    </svg>
  );
}
