import { useMotionPreference } from "../lib/motion-context";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, m } from "framer-motion";
import { Icon } from "./FigmaIcon";
import { useApp } from "../lib/app-context";
import { StorefrontNav } from "./StorefrontNav";

const routes = {
  home: "/",
  products: "/linh-kien",
  builds: "/pc-build-san",
  builder: "/build-pc",
  "Tài khoản": "/tai-khoan",
  "Đơn hàng": "/don-hang",
  "Cấu hình đã lưu": "/cau-hinh-da-luu",
  "Lịch sử AI": "/lich-su-ai",
  "Quản trị": "/quan-tri",
  "Nhân viên": "/quan-tri/don-hang",
  "Đơn giao của tôi": "/giao-hang",
  "Đăng nhập": "/dang-nhap",
  "Đăng ký": "/dang-ky",
  "Bảo hành": "/bao-hanh",
};
export function Header({ theme, setTheme, openSearch }) {
  const { reduced: reduce } = useMotionPreference();
  const navigate = useNavigate();
  const { user, logout, cart } = useApp();
  const [mobile, setMobile] = useState(false),
    [account, setAccount] = useState(false),
    [search, setSearch] = useState("");
  const wrap = useRef(null);
  useEffect(() => {
    const close = (e) => {
      if (!wrap.current?.contains(e.target)) setAccount(false);
    };
    const escape = (e) => {
      if (e.key === "Escape") {
        setAccount(false);
        setMobile(false);
      }
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", escape);
    };
  }, []);
  function go(p) {
    setMobile(false);
    setAccount(false);
    navigate(routes[p]);
  }
  const count = (cart.lines || cart.items).reduce((sum, p) => sum + p.quantity, 0);
  const links = user
    ? [
        "Tài khoản",
        "Đơn hàng",
        "Cấu hình đã lưu",
        "Lịch sử AI",
        ...(user.role === "admin" ? ["Quản trị"] : []),
        ...(user.role === "employee" ? ["Nhân viên"] : []),
        ...(user.role === "shipper" ? ["Đơn giao của tôi"] : []),
        "Đăng xuất",
      ]
    : ["Đăng nhập", "Đăng ký"];
  return (
    <>
      <div className="announcement">
        <span>Lắp ráp đam mê. Khởi tạo khác biệt.</span>
        <span>
          <button onClick={() => go("builder")}>
            Tư vấn cấu hình miễn phí <Icon name="arrow" size={13} />
          </button>
        </span>
      </div>
      <header className="storefront-header">
        <div className="header-inner">
          <button
            className="logo"
            onClick={() => go("home")}
            aria-label="PCMaker — Trang chủ"
          >
            <span className="logo-symbol">
              P<span>↗</span>
            </span>
            PC<span>Maker</span>
            <i />
          </button>
          <StorefrontNav mobile={mobile} onNavigate={() => { setMobile(false); setAccount(false); }}>
            <button
              className="mobile-search"
              onClick={() => {
                setMobile(false);
                openSearch();
              }}
            >
              <Icon name="search" size={16} />
              Tìm kiếm sản phẩm
            </button>
            <button
              className="mobile-search"
              aria-label="Đổi giao diện"
              onClick={() => {
                setTheme(theme === "light" ? "dark" : "light");
                setMobile(false);
              }}
            >
              <Icon name="sun" size={16} />
              Giao diện {theme === "light" ? "tối" : "sáng"}
            </button>
          </StorefrontNav>
          <div className="header-actions">
            <form
              className="search"
              onSubmit={(e) => {
                e.preventDefault();
                navigate(`/linh-kien?tim=${encodeURIComponent(search)}`);
              }}
            >
              <Icon name="search" size={17} />
              <input
                aria-label="Tìm kiếm sản phẩm"
                placeholder="Tìm kiếm sản phẩm..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
              <kbd>/</kbd>
            </form>
            <button
              className="icon-button"
              aria-label="Đổi giao diện"
              onClick={() => setTheme(theme === "light" ? "dark" : "light")}
            >
              <Icon name="sun" />
            </button>
            <div className="account-wrap" ref={wrap}>
              <button
                className="icon-button"
                aria-label="Tài khoản"
                aria-expanded={account}
                onClick={() => setAccount(!account)}
              >
                <Icon name="user" />
              </button>
              <AnimatePresence initial={false}>
              {account && (
                <m.div className="dropdown"
                  initial={reduce ? false : { opacity: 0, y: -6, scale: 0.98 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: reduce ? 0 : -4, pointerEvents: "none" }}
                  transition={{ duration: reduce ? 0 : 0.16 }}
                >
                  {links.map((label) => (
                    <button
                      key={label}
                      onClick={() => {
                        if (label === "Đăng xuất") {
                          logout();
                          setAccount(false);
                          navigate("/");
                        } else go(label);
                      }}
                    >
                      {label}
                    </button>
                  ))}
                </m.div>
              )}
              </AnimatePresence>
            </div>
            <button
              className="icon-button cart-icon"
              aria-label={`Giỏ hàng (${count})`}
              onClick={() => navigate("/gio-hang")}
            >
              <Icon name="cart" />
              <m.span key={count}
                initial={reduce ? false : { scale: 0.65 }}
                animate={{ scale: 1 }}
                transition={{ type: "spring", stiffness: 420, damping: 18 }}
              >{count}</m.span>
            </button>
            <button
              className="mobile-toggle icon-button"
              aria-label="Menu"
              aria-expanded={mobile}
              onClick={() => setMobile(!mobile)}
            >
              <Icon name={mobile ? "close" : "menu"} />
            </button>
          </div>
        </div>
      </header>
    </>
  );
}
export function Footer() {
  const navigate = useNavigate();
  const destinations = {
    "Linh kiện": "/linh-kien",
    "PC build sẵn": "/pc-build-san",
    "Build PC với AI": "/build-pc",
    "Thông tin cá nhân": "/tai-khoan",
    "Đơn hàng": "/don-hang",
    "Cấu hình đã lưu": "/cau-hinh-da-luu",
    "Mua hàng & thanh toán": "/thanh-toan",
    "Bảo hành": "/bao-hanh",
    "Liên hệ tư vấn": "/build-pc",
  };
  return (
    <footer>
      <div className="container footer-grid">
        <div>
          <button className="logo" onClick={() => navigate("/")}>
            PC<span>Maker</span>
            <i />
          </button>
          <p>
            Không chỉ là một chiếc PC.
            <br />
            Là khởi đầu cho những điều bạn muốn làm.
          </p>
          <span className="footer-tag">
            LẮP RÁP ĐAM MÊ. KHỞI TẠO KHÁC BIỆT.
          </span>
        </div>
        {[
          ["Khám phá", ["Linh kiện", "PC build sẵn", "Build PC với AI"]],
          ["Tài khoản", ["Thông tin cá nhân", "Đơn hàng", "Cấu hình đã lưu"]],
          ["Hỗ trợ", ["Mua hàng & thanh toán", "Bảo hành", "Liên hệ tư vấn"]],
        ].map(([title, links]) => (
          <div key={title}>
            <h4>{title}</h4>
            {links.map((l) => (
              <button key={l} onClick={() => navigate(destinations[l])}>
                {l}
              </button>
            ))}
          </div>
        ))}
      </div>
      <div className="container footer-bottom">
        <span>© 2026 PCMaker. Đồ án chuyên ngành.</span>
        <span>Thiết kế cho đam mê. Xây dựng cho tương lai.</span>
        <span>Tiếng Việt · VNĐ</span>
      </div>
    </footer>
  );
}
