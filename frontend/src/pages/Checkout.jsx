import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Ticket, CheckCircle2, X } from "lucide-react";
import { api, errorMessage } from "../lib/api";
import { useApp } from "../lib/app-context";
import { useMutation, useResource } from "../lib/resources";
import { savedShippingAddress, useCheckoutProfile } from "../lib/checkout-profile";
import { currency, productName } from "../lib/format";
import { Notice } from "../components/UI";
import {
  AddressFields,
  PageHeading,
  ResourceState,
} from "../components/CommerceUI";

function CheckoutForm({ parts, subtotal, fromBuild, profile, profileState }) {
  const { refreshCart, refreshCatalog, notify } = useApp();
  const navigate = useNavigate();
  const [editedFields, setEditedFields] = useState({});
  const address = { ...savedShippingAddress(profile), ...editedFields };
  function changeAddress(next) {
    setEditedFields(previous => {
      const changes = { ...previous };
      for (const key of Object.keys(address)) if (next[key] !== address[key]) changes[key] = next[key];
      return changes;
    });
  }
  const [method, setMethod] = useState("COD");
  const [voucherInput, setVoucherInput] = useState("");
  const [appliedVoucher, setAppliedVoucher] = useState(null);
  const [voucherBusy, setVoucherBusy] = useState(false);
  const [voucherError, setVoucherError] = useState("");
  const hasPrebuiltGroup = parts.some((p) => p.kind === "prebuilt");
  const totalItemCount = parts.reduce(
    (sum, p) => sum + (p.kind === "prebuilt" ? (p.items?.length || 5) * p.quantity : Number(p.quantity || 1)),
    0,
  );
  const voucherQuery = `/orders/vouchers/available?raw_subtotal=${subtotal}&item_count=${totalItemCount}&has_prebuilt_group=${hasPrebuiltGroup}`;
  const availableVouchersState = useResource(voucherQuery);
  const availableVouchers = availableVouchersState.data?.data || [];
  const options = useResource("/payments/options", null, { refreshOnFocus: true });
  const methods = options.data?.data || [];
  const mutation = useMutation();

  async function applyVoucherCode(codeToApply) {
    const clean = (codeToApply ?? voucherInput).trim().toUpperCase();
    if (!clean) {
      setAppliedVoucher(null);
      setVoucherError("");
      return;
    }
    setVoucherBusy(true);
    setVoucherError("");
    try {
      const response = await api.post("/orders/vouchers/preview", {
        voucher_code: clean,
        raw_subtotal: subtotal,
        item_count: totalItemCount,
        has_prebuilt_group: hasPrebuiltGroup,
      });
      const data = response.data.data;
      setAppliedVoucher(data);
      setVoucherInput(data.voucher_code || clean);
      notify(`Đã áp dụng mã ${data.voucher_code}: giảm ${currency(data.discount_amount)}.`);
    } catch (err) {
      setAppliedVoucher(null);
      setVoucherError(errorMessage(err));
    } finally {
      setVoucherBusy(false);
    }
  }

  function clearVoucher() {
    setAppliedVoucher(null);
    setVoucherInput("");
    setVoucherError("");
  }

  const discountAmount = appliedVoucher?.discount_amount || 0;
  const finalTotal = Math.max(0, subtotal - discountAmount);

  async function submit(e) {
    e.preventDefault();
    const response = await mutation.run(() =>
      api.post(fromBuild ? "/orders/create" : "/orders/create-from-cart", {
        shipping_address: address,
        payment_method: method,
        voucher_code: appliedVoucher?.voucher_code || null,
        items: fromBuild
          ? parts.map((p) => ({ product_id: p._id, quantity: p.quantity }))
          : [],
      }),
    );
    if (response.ok) {
      refreshCart();
      refreshCatalog();
      notify("Đơn hàng đã được tạo.");
      navigate(`/don-hang/${response.data.data._id}`, { replace: true });
    }
  }
  return (
    <form className="builder-layout checkout-form" onSubmit={submit}>
      <section className="panel">
        <h2>Thông tin nhận hàng</h2>
        <p className="muted">Thông tin đã lưu trong tài khoản được tự điền. Bạn có thể đổi người nhận cho đơn này.</p>
        {profileState.loading && <p className="muted" role="status">Đang cập nhật thông tin đã lưu…</p>}
        {profileState.error && <Notice kind="error">{profileState.error}<button type="button" className="text-link" onClick={profileState.reload}>Tải lại thông tin</button></Notice>}
        <fieldset disabled={mutation.busy}>
          <AddressFields value={address} onChange={changeAddress} />
          {Object.keys(editedFields).length > 0 && <button type="button" className="text-link" onClick={()=>{setEditedFields({});profileState.reload();}}>Dùng thông tin đã lưu</button>}
          <h2 className="form-section-title">Mã ưu đãi / Voucher &amp; Chiết khấu trọn bộ PC</h2>
          <div className="voucher-box">
            <div className="voucher-input-row">
              <div className="search-field">
                <Ticket size={17} />
                <input
                  type="text"
                  aria-label="Mã giảm giá"
                  placeholder="Nhập mã voucher (VD: PCMAKER100K, BUILDPC5)..."
                  value={voucherInput}
                  onChange={(e) => setVoucherInput(e.target.value.toUpperCase())}
                />
              </div>
              <button
                type="button"
                className="button button-outline"
                disabled={voucherBusy || !voucherInput.trim()}
                onClick={() => applyVoucherCode(voucherInput)}
              >
                {voucherBusy ? "Đang kiểm tra…" : "Áp dụng"}
              </button>
              {appliedVoucher && (
                <button
                  type="button"
                  className="icon-button"
                  aria-label="Gỡ mã voucher"
                  onClick={clearVoucher}
                >
                  <X size={16} />
                </button>
              )}
            </div>
            {voucherError && <Notice kind="error">{voucherError}</Notice>}
            {appliedVoucher && (
              <div className="voucher-applied-banner">
                <CheckCircle2 size={16} />
                <span>
                  Đã áp dụng <strong>{appliedVoucher.voucher_code}</strong> — tiết kiệm{" "}
                  <strong>{currency(appliedVoucher.discount_amount)}</strong>
                </span>
              </div>
            )}
            {availableVouchers.length > 0 && (
              <div className="voucher-list">
                {availableVouchers.map((v) => {
                  const selected = appliedVoucher?.voucher_code === v.code;
                  return (
                    <div
                      key={v.code}
                      className={`voucher-card ${v.eligible ? "eligible" : "ineligible"} ${selected ? "selected" : ""}`}
                    >
                      <div className="voucher-card-info">
                        <strong>
                          <Ticket size={14} /> {v.code} — {v.title}
                        </strong>
                        <small>{v.description}</small>
                        {!v.eligible && v.ineligible_reason && (
                          <small className="warning-text">{v.ineligible_reason}</small>
                        )}
                      </div>
                      <button
                        type="button"
                        className={`button ${selected ? "button-primary" : "button-outline"}`}
                        disabled={!v.eligible || voucherBusy}
                        onClick={() =>
                          selected ? clearVoucher() : applyVoucherCode(v.code)
                        }
                      >
                        {selected
                          ? "Đã chọn"
                          : v.eligible
                            ? `Giảm ${currency(v.estimated_discount)}`
                            : "Chưa đủ ĐK"}
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
          <h2 className="form-section-title">Phương thức thanh toán</h2>
          <div className="payment-options">
            {methods.map(({code, label, description, enabled}) => (
              <label key={code} className={!enabled ? "payment-disabled" : ""}>
                <input
                  type="radio"
                  name="payment-method"
                  value={code}
                  disabled={!enabled}
                  checked={method === code}
                  onChange={() => setMethod(code)}
                />
                <span><strong>{label}</strong><small>{enabled ? description : "Cửa hàng chưa cấu hình tài khoản ngân hàng."}</small></span>
              </label>
            ))}
          </div>
          {options.loading && <p className="muted">Đang tải phương thức thanh toán…</p>}
          {options.error && <Notice kind="error">{options.error}<button type="button" className="text-link" onClick={options.reload}>Thử lại</button></Notice>}
          <Notice>QR chuyển khoản hiển thị sau khi đặt đơn. Cửa hàng xác nhận thanh toán sau khi kiểm tra tiền nhận.</Notice>
          {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
        </fieldset>
      </section>
      <aside className="panel summary">
        <h2>Đơn hàng của bạn</h2>
        <div className="checkout-parts">
          {parts.map((p) => (
            <div key={p.key || p._id || p.product_id}>
              <span>
                {productName(p)} × {p.quantity}
              </span>
              <strong>
                {currency((p.best_price ?? p.price) * p.quantity)}
              </strong>
            </div>
          ))}
        </div>
        <div className="summary-line">
          <span>Tạm tính</span>
          <strong>{currency(subtotal)}</strong>
        </div>
        {discountAmount > 0 && (
          <div className="summary-line discount-line">
            <span>Ưu đãi ({appliedVoucher?.voucher_code})</span>
            <strong>-{currency(discountAmount)}</strong>
          </div>
        )}
        <div className="summary-line">
          <span>Giao hàng nội tỉnh</span>
          <strong className="freeship-tag">Miễn phí (0 ₫)</strong>
        </div>
        <div className="summary-line total">
          <span>Tổng thanh toán</span>
          <strong>{currency(finalTotal)}</strong>
        </div>
        <p className="muted">Giá và tồn kho được kiểm tra lại khi đặt đơn.</p>
        <button className="primary full" disabled={mutation.busy || options.loading || !methods.some(m=>m.code===method && m.enabled)}>
          {mutation.busy ? "Đang tạo đơn…" : "Xác nhận đặt hàng"}
        </button>
      </aside>
    </form>
  );
}
export default function Checkout() {
  const [params] = useSearchParams();
  const fromBuild = params.get("nguon") === "cau-hinh";
  const { cart, cartLoading, cartError, refreshCart, items } = useApp();
  const profileState = useCheckoutProfile();
  const buildPurchaseItems = fromBuild ? items.filter((p) => !p.owned) : [];
  const parts = fromBuild ? buildPurchaseItems : (cart.lines || cart.items);
  const subtotal = fromBuild
    ? buildPurchaseItems.reduce((sum, p) => sum + p.best_price * p.quantity, 0)
    : cart.total_price;
  return (
    <main className="container inner-page">
      <PageHeading
        title="Hoàn tất đặt hàng"
        description="Điền địa chỉ nhận hàng và đối chiếu tổng tiền."
        back={fromBuild ? "/build-pc" : "/gio-hang"}
      />
      <ResourceState
        resource={{
          loading: !fromBuild && cartLoading,
          error: !fromBuild && cartError,
          reload: refreshCart,
        }}
        empty={!parts.length}
        emptyTitle="Chưa có linh kiện để đặt hàng"
        emptyDescription="Chọn linh kiện trước khi tiếp tục."
        action={
          <Link to="/linh-kien" className="primary">
            Chọn linh kiện
          </Link>
        }
      >
        {parts.length > 0 && (
          <ResourceState resource={{ loading: !profileState.profile && profileState.loading, error: !profileState.profile && profileState.error, reload: profileState.reload }}>
          {profileState.profile && <CheckoutForm
            parts={parts}
            subtotal={subtotal}
            fromBuild={fromBuild}
            profile={profileState.profile}
            profileState={profileState}
          />}
          </ResourceState>
        )}
      </ResourceState>
    </main>
  );
}
