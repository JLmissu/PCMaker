import { useMotionPreference } from "./lib/motion-context";
import { MotionPreferenceProvider } from "./lib/motion-preference";
import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import {
  BrowserRouter,
  Link,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import {
  AnimatePresence,
  LazyMotion,
  domAnimation,
  m,
} from "framer-motion";
import {
  Search,
  X,
  CheckCircle2,
  AlertTriangle,
  ArrowUpRight,
} from "lucide-react";
import { api, errorMessage, fetchCatalog, getHealth } from "./lib/api";
import { AppContext, useApp } from "./lib/app-context";
import { Dialog, Loading } from "./components/UI";
import { Header, Footer } from "./components/FigmaChrome";
import { CompareBar } from "./components/ProductCompare";
import { RouteMotion } from "./components/Motion";
import Home from "./pages/Home";
import Auth from "./pages/Auth";
import PasswordRecovery from "./pages/PasswordRecovery";

const Builder = lazy(() => import("./pages/Builder"));
const Catalog = lazy(() => import("./pages/Catalog"));
const Product = lazy(() => import("./pages/Product"));
const Prebuilts = lazy(() => import("./pages/Prebuilts"));
const Cart = lazy(() => import("./pages/Cart"));
const Checkout = lazy(() => import("./pages/Checkout"));
const Account = lazy(() => import("./pages/Account"));
const Orders = lazy(() => import("./pages/Orders"));
const SavedConfigs = lazy(() => import("./pages/SavedConfigs"));
const Payments = lazy(() => import("./pages/Payments"));
const Warranties = lazy(() => import("./pages/Warranties"));
const AIHistory = lazy(() => import("./pages/AIHistory"));
const Admin = lazy(() => import("./pages/Admin"));
const Delivery = lazy(() => import("./pages/Delivery"));
const emptyCart = { items: [], total_price: 0 };

function Guard({ children, admin = false, roles = null }) {
  const { user, authReady } = useApp();
  const location = useLocation();
  if (!authReady)
    return (
      <main className="route-loading">
        <Loading>Đang xác thực tài khoản…</Loading>
      </main>
    );
  if (!user)
    return (
      <Navigate
        replace
        to={`/dang-nhap?next=${encodeURIComponent(location.pathname + location.search)}`}
      />
    );
  if ((admin && user.role !== "admin") || (roles && !roles.includes(user.role)))
    return (
      <main className="container commerce-page commerce-empty">
        <AlertTriangle size={38} />
        <h1>Tài khoản chưa có quyền truy cập trang này.</h1>
        <Link to="/tai-khoan" className="button button-primary">
          Về tài khoản
        </Link>
      </main>
    );
  return children;
}
function storedUser() {
  try {
    return JSON.parse(sessionStorage.getItem("pcmaker-user"));
  } catch {
    return null;
  }
}

function Shell() {
  const location = useLocation();
  const authPage=["/dang-nhap","/dang-ky","/quen-mat-khau","/dat-lai-mat-khau"].includes(location.pathname);
  const adminPage=location.pathname.startsWith("/quan-tri");
  const navigate = useNavigate();
  const { reduced: reduce } = useMotionPreference();
  const [catalog, setCatalog] = useState({ categories: [], products: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [health, setHealth] = useState(null);
  const [reload, setReload] = useState(0);
  const [items, setItems] = useState([]);
  const [compareItems, setCompareItems] = useState([]);
  const [compareOpen, setCompareOpen] = useState(false);
  const restored = useRef(false);
  const [token, setToken] = useState(() =>
    sessionStorage.getItem("pcmaker-token"),
  );
  const [user, setUser] = useState(storedUser);
  const [authReady, setAuthReady] = useState(
    () => !sessionStorage.getItem("pcmaker-token"),
  );
  const [cartVersion, setCartVersion] = useState(0);
  const [cartRecord, setCartRecord] = useState(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [toast, setToast] = useState(null);
  const toastTimer = useRef(null);
  const [theme, setTheme] = useState(
    () => localStorage.getItem("pcmaker-theme-figma") || "dark",
  );
  const notify = useCallback((message, kind = "success") => {
    clearTimeout(toastTimer.current);
    setToast({ message, kind });
    toastTimer.current = setTimeout(() => setToast(null), 5000);
  }, []);
  const clearSession = useCallback(() => {
    sessionStorage.removeItem("pcmaker-token");
    sessionStorage.removeItem("pcmaker-user");
    setToken(null);
    setUser(null);
    setAuthReady(true);
  }, []);
  useEffect(() => {
    const expired = () => {
      clearSession();
      notify("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.", "error");
    };
    window.addEventListener("pcmaker:session-expired", expired);
    return () => window.removeEventListener("pcmaker:session-expired", expired);
  }, [clearSession, notify]);
  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    api
      .get("/users/profile", { signal: controller.signal })
      .then((response) => {
        if (controller.signal.aborted) return;
        const profile = response.data.data;
        const current = { ...profile, id: profile._id };
        setUser(current);
        sessionStorage.setItem("pcmaker-user", JSON.stringify(current));
        setAuthReady(true);
      })
      .catch((failure) => {
        if (!controller.signal.aborted) {
          clearSession();
          if (failure.response?.status !== 401)
            notify(errorMessage(failure), "error");
        }
      });
    return () => controller.abort();
  }, [token, clearSession, notify]);
  const cartKey = `${token || ""}:${cartVersion}`;
  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    api
      .get("/cart/", { signal: controller.signal })
      .then((response) => {
        if (!controller.signal.aborted)
          setCartRecord({ key: cartKey, data: response.data.data });
      })
      .catch((failure) => {
        if (!controller.signal.aborted)
          setCartRecord({ key: cartKey, error: errorMessage(failure) });
      });
    return () => controller.abort();
  }, [token, cartKey]);
  const cartState = token && cartRecord?.key === cartKey ? cartRecord : null;
  const cart = cartState?.data || emptyCart;
  const refreshCart = useCallback(
    () => setCartVersion((value) => value + 1),
    [],
  );
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("pcmaker-theme-figma", theme);
  }, [theme]);
  useEffect(() => {
    const controller = new AbortController();
    getHealth(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setHealth(data);
      })
      .catch(() => {});
    fetchCatalog(controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setCatalog(data);
        if (!restored.current) {
          restored.current = true;
          try {
            const saved = JSON.parse(
              localStorage.getItem("pcmaker-build") || "[]",
            );
            if (Array.isArray(saved))
              setItems(
                saved
                  .slice(0, 50)
                  .map((item) => {
                    if (item?.external && typeof item.product_id === "string" && item.product_id.startsWith("ext-")) {
                      return {
                        _id: item.product_id,
                        product_id: item.product_id,
                        external: true,
                        owned: true,
                        category_slug: item.category_slug,
                        name: item.name,
                        sku: item.sku || item.product_id,
                        brand: item.brand || "Ngoài kho",
                        best_price: 0,
                        stock_quantity: 1,
                        quantity: 1,
                        specs: item.specs || {},
                        images: Array.isArray(item.images)
                          ? item.images
                              .filter(
                                (src) =>
                                  typeof src === "string" &&
                                  (src.startsWith("data:image/") ||
                                    src.startsWith("/media/") ||
                                    src.startsWith("https://") ||
                                    src.startsWith("http://")),
                              )
                              .slice(0, 1)
                          : [],
                      };
                    }
                    const p = data.products.find(
                      (product) => product._id === item.product_id,
                    );
                    const category = data.categories.find(
                      (c) => c.slug === p?.category_slug,
                    );
                    return p
                      ? {
                          ...p,
                          owned: Boolean(item.owned),
                          quantity:
                            category?.allow_multiple &&
                            Number.isInteger(item.quantity)
                              ? Math.max(
                                  1,
                                  Math.min(p.stock_quantity, item.quantity),
                                )
                              : 1,
                        }
                      : null;
                  })
                  .filter(Boolean),
              );
          } catch {
            localStorage.removeItem("pcmaker-build");
          }
        } else
          setItems((current) =>
            current
              .map((p) => {
                if (p.external) return p;
                const fresh = data.products.find(
                  (product) => product._id === p._id,
                );
                return fresh
                  ? {
                      ...p,
                      ...fresh,
                      owned: Boolean(p.owned),
                      quantity: Math.max(
                        1,
                        Math.min(fresh.stock_quantity, p.quantity),
                      ),
                    }
                  : null;
              })
              .filter(Boolean),
          );
      })
      .catch((failure) => {
        if (!controller.signal.aborted) setError(errorMessage(failure));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [reload]);
  useEffect(() => {
    if (restored.current)
      localStorage.setItem(
        "pcmaker-build",
        JSON.stringify(
          items.map((p) =>
            p.external
              ? {
                  product_id: p._id,
                  quantity: p.quantity,
                  owned: true,
                  external: true,
                  category_slug: p.category_slug,
                  name: p.name,
                  sku: p.sku,
                  brand: p.brand || "Ngoài kho",
                  specs: p.specs || {},
                  ...(p.images?.length ? { images: p.images.slice(0, 1) } : {}),
                }
              : {
                  product_id: p._id,
                  quantity: p.quantity,
                  ...(p.owned ? { owned: true } : {}),
                },
          ),
        ),
      );
  }, [items]);
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
    const title = {
      "/dang-nhap": "Đăng nhập",
      "/dang-ky": "Đăng ký",
      "/linh-kien": "Linh kiện",
      "/build-pc": "Build PC với AI",
      "/pc-build-san": "PC build sẵn",
      "/gio-hang": "Giỏ hàng",
      "/dat-hang": "Đặt hàng",
      "/tai-khoan": "Tài khoản",
      "/don-hang": "Đơn hàng",
      "/bao-hanh": "Bảo hành",
      "/thanh-toan": "Thanh toán",
      "/cau-hinh-da-luu": "Cấu hình đã lưu",
      "/lich-su-ai": "Lịch sử AI",
    }[location.pathname];
    document.title = title
      ? `${title} | PCMaker`
      : location.pathname.startsWith("/quan-tri")
        ? "Quản trị | PCMaker"
        : "PCMaker | Linh kiện & Build PC với AI";
    if (location.hash)
      requestAnimationFrame(() =>
        document
          .getElementById(location.hash.slice(1))
          ?.scrollIntoView({ behavior: reduce ? "instant" : "smooth" }),
      );
  }, [location.pathname, location.hash, reduce]);
  useEffect(() => () => clearTimeout(toastTimer.current), []);
  const refreshCatalog = () => {
    setLoading(true);
    setError("");
    setReload((v) => v + 1);
  };
  function signIn(response) {
    sessionStorage.setItem("pcmaker-token", response.access_token);
    sessionStorage.setItem("pcmaker-user", JSON.stringify(response.user));
    setAuthReady(false);
    setToken(response.access_token);
    setUser(response.user);
    refreshCart();
  }
  function logout(silent=false) {
    clearSession();
    if (!silent) notify("Đã đăng xuất.");
  }
  function updateUser(profile) {
    const current = { ...profile, id: profile._id || profile.id };
    setUser(current);
    sessionStorage.setItem("pcmaker-user", JSON.stringify(current));
    window.dispatchEvent(new Event("pcmaker:profile-updated"));
  }
  function openLogin(next = location.pathname + location.search) {
    navigate(`/dang-nhap?next=${encodeURIComponent(next)}`);
  }
  function choose(product) {
    const isOwned = Boolean(product.owned);
    const category = catalog.categories.find(
      (c) => c.slug === product.category_slug,
    );
    setItems((current) => {
      if (current.some((p) => p._id === product._id)) {
        return current.map((p) =>
          p._id === product._id ? { ...p, owned: isOwned } : p,
        );
      }
      return [
        ...current.filter(
          (p) =>
            p.category_slug !== product.category_slug ||
            (category?.allow_multiple &&
              (product.category_slug !== "ram" ||
                p.specs?.memory_type === product.specs?.memory_type)),
        ),
        { ...product, quantity: 1, owned: isOwned },
      ];
    });
    navigate(isOwned ? "/build-pc" : "/build-pc?che-do=thu-cong");
    notify(
      isOwned
        ? "Đã thêm linh kiện ở trạng thái Đã có sẵn (0 ₫). Bạn có thể bấm Tìm cấu hình phù hợp để AI ghép phần còn lại."
        : "Đã thêm linh kiện vào cấu hình của bạn.",
    );
  }
  async function addCart(product, quantity = 1) {
    if (!user) {
      openLogin();
      return false;
    }
    try {
      await api.post("/cart/add", { product_id: product._id, quantity });
      refreshCart();
      notify("Đã thêm vào giỏ hàng.");
      return true;
    } catch (failure) {
      notify(errorMessage(failure), "error");
      return false;
    }
  }
  function toggleCompare(product) {
    setCompareItems((current) => {
      if (current.some((p) => p._id === product._id)) {
        return current.filter((p) => p._id !== product._id);
      }
      if (current.length > 0 && current[0].category_slug !== product.category_slug) {
        notify("Đã chuyển khay so sánh sang danh mục linh kiện mới.");
        return [product];
      }
      if (current.length >= 3) {
        notify("Chỉ so sánh tối đa 3 linh kiện cùng lúc.", "error");
        return current;
      }
      return [...current, product];
    });
  }
  function removeCompare(productId) {
    setCompareItems((current) => current.filter((p) => p._id !== productId));
  }
  function clearCompare() {
    setCompareItems([]);
    setCompareOpen(false);
  }
  function compareSamePrice(baseProduct) {
    const target = baseProduct || compareItems[0];
    if (!target) return;
    const targetPrice = Number(target.best_price || 0);
    const peers = catalog.products
      .filter(
        (p) =>
          p.category_slug === target.category_slug &&
          p._id !== target._id &&
          p.stock_quantity > 0,
      )
      .sort(
        (a, b) =>
          Math.abs(Number(a.best_price || 0) - targetPrice) -
          Math.abs(Number(b.best_price || 0) - targetPrice),
      )
      .slice(0, 2);
    setCompareItems([target, ...peers]);
    setCompareOpen(true);
    notify("Đã nạp 3 sản phẩm cùng tầm giá để đối chiếu.");
  }
  const context = {
    user,
    token,
    authReady,
    signIn,
    logout,
    updateUser,
    notify,
    catalog,
    loading,
    error,
    refreshCatalog,
    health,
    items,
    setItems,
    choose,
    addCart,
    compareItems,
    setCompareItems,
    toggleCompare,
    removeCompare,
    clearCompare,
    compareSamePrice,
    compareOpen,
    setCompareOpen,
    openLogin,
    cart,
    cartLoading: Boolean(token) && !cartState,
    cartError: cartState?.error,
    refreshCart,
  };
  return (
    <AppContext.Provider value={context}>
      <div className={theme === "light" ? "app light" : "app"}>
        <a className="skip-link" href="#main-content">
          Bỏ qua menu, đến nội dung
        </a>
        {!authPage && !adminPage && <Header
          theme={theme}
          setTheme={setTheme}
          openSearch={() => setSearchOpen(true)}
        />}
        <Suspense
          fallback={
            <main className="route-loading">
              <Loading />
            </main>
          }
        >
          <RouteMotion route={adminPage ? "/management" : (location.state?.background || location).pathname}>
            <Routes location={location.state?.background || location}>
              <Route
                path="/"
                element={
                  <Home
                    catalog={catalog}
                    loading={loading}
                    error={error}
                    retry={refreshCatalog}
                  />
                }
              />
              <Route
                path="/linh-kien"
                element={
                  <Catalog
                    catalog={catalog}
                    loading={loading}
                    error={error}
                    retry={refreshCatalog}
                    onChoose={choose}
                  />
                }
              />
              <Route
                path="/san-pham/:slug"
                element={
                  <>
                    <Catalog
                      catalog={catalog}
                      loading={loading}
                      error={error}
                      retry={refreshCatalog}
                      onChoose={choose}
                    />
                    <Product />
                  </>
                }
              />
              <Route path="/pc-build-san" element={<Prebuilts />} />
              <Route
                path="/pc-build-san/:slug"
                element={
                  <>
                    <Prebuilts />
                    <Prebuilts detail />
                  </>
                }
              />
              <Route
                path="/build-pc"
                element={
                  <Builder
                    catalog={catalog}
                    loading={loading}
                    error={error}
                    retry={refreshCatalog}
                    items={items}
                    setItems={setItems}
                    user={user}
                    openLogin={openLogin}
                    notify={notify}
                  />
                }
              />
              <Route path="/dang-nhap" element={<Auth key="login" />} />
              <Route
                path="/dang-ky"
                element={<Auth register key="register" />}
              />
              <Route
                path="/gio-hang"
                element={
                  <Guard>
                    <Cart />
                  </Guard>
                }
              />
              <Route
                path="/dat-hang"
                element={
                  <Guard>
                    <Checkout />
                  </Guard>
                }
              />
              <Route
                path="/tai-khoan"
                element={
                  <Guard>
                    <Account />
                  </Guard>
                }
              />
              <Route
                path="/don-hang"
                element={
                  <Guard>
                    <Orders />
                  </Guard>
                }
              />
              <Route
                path="/don-hang/:id"
                element={
                  <Guard>
                    <Orders detail />
                  </Guard>
                }
              />
              <Route
                path="/thanh-toan"
                element={
                  <Guard>
                    <Payments />
                  </Guard>
                }
              />
              <Route
                path="/bao-hanh"
                element={
                  <Guard>
                    <Warranties />
                  </Guard>
                }
              />
              <Route
                path="/cau-hinh-da-luu"
                element={
                  <Guard>
                    <SavedConfigs />
                  </Guard>
                }
              />
              <Route
                path="/lich-su-ai"
                element={
                  <Guard>
                    <AIHistory />
                  </Guard>
                }
              />
              <Route path="/quen-mat-khau" element={<PasswordRecovery key="forgot" />} />
              <Route path="/dat-lai-mat-khau" element={<Navigate to="/quen-mat-khau" replace />} />
              <Route path="/giao-hang" element={<Guard roles={["shipper"]}><Delivery /></Guard>} />
              <Route
                path="/quan-tri/*"
                element={
                  <Guard roles={["admin","employee"]}>
                    <Admin />
                  </Guard>
                }
              />
              <Route
                path="*"
                element={
                  <main className="container commerce-page commerce-empty">
                    <h1>Trang này chưa tồn tại.</h1>
                    <Link className="button button-primary" to="/">
                      Về trang chủ
                    </Link>
                  </main>
                }
              />
            </Routes>
            {location.state?.background && (
              <Routes>
                <Route path="/san-pham/:slug" element={<Product />} />
                <Route
                  path="/pc-build-san/:slug"
                  element={<Prebuilts detail />}
                />
              </Routes>
            )}
          </RouteMotion>
        </Suspense>
        {!authPage && !adminPage && <CompareBar />}
        {!authPage && !adminPage && <Footer />}
        {searchOpen && (
          <Dialog title="Tìm linh kiện" onClose={() => setSearchOpen(false)}>
            <form
              className="global-search"
              onSubmit={(e) => {
                e.preventDefault();
                setSearchOpen(false);
                navigate(`/linh-kien?tim=${encodeURIComponent(search)}`);
              }}
            >
              <label htmlFor="global-search">
                Tên sản phẩm, thương hiệu hoặc mã hàng
              </label>
              <div className="search-field">
                <Search size={18} />
                <input
                  id="global-search"
                  autoFocus
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Intel, Kingston, RTX…"
                />
              </div>
              <button className="button button-primary">
                Tìm kiếm <ArrowUpRight size={18} />
              </button>
            </form>
          </Dialog>
        )}
        <AnimatePresence>
          {toast && (
            <m.div
              key={toast.message}
              initial={reduce ? false : { opacity: 0, y: 16, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: reduce ? 0 : 8 }}
              transition={{ duration: reduce ? 0 : 0.2 }}
              className={`toast ${toast.kind === "error" ? "toast-error" : ""}`}
              role={toast.kind === "error" ? "alert" : "status"}
            >
              {toast.kind === "error" ? (
                <AlertTriangle size={19} />
              ) : (
                <CheckCircle2 size={19} />
              )}
              <span>{toast.message}</span>
              <button
                className="icon-button"
                aria-label="Đóng thông báo"
                onClick={() => setToast(null)}
              >
                <X size={17} />
              </button>
            </m.div>
          )}
        </AnimatePresence>
      </div>
    </AppContext.Provider>
  );
}
export default function App() {
  return (
    <BrowserRouter>
      <LazyMotion features={domAnimation}>
        <MotionPreferenceProvider>
          <Shell />
        </MotionPreferenceProvider>
      </LazyMotion>
    </BrowserRouter>
  );
}
