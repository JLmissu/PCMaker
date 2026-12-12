import { useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { Star, Trash2, CheckCircle2, Scale, Sparkles } from "lucide-react";
import { Icon } from "../components/FigmaIcon";
import { Stock } from "../components/FigmaCards";
import { ProductPhoto } from "../components/ProductPhoto";
import { api,imageUrl } from "../lib/api";
import { useApp } from "../lib/app-context";
import { date, useMutation, useResource } from "../lib/resources";
import { currency, productName, specLabels, specSummary } from "../lib/format";
import { Dialog, Notice } from "../components/UI";
import { Field, ResourceState } from "../components/CommerceUI";

function Reviews({ product }) {
  const { user, openLogin, notify, refreshCatalog } = useApp();
  const resource = useResource(`/reviews/product/${product._id}`);
  const mutation = useMutation();
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [deleting, setDeleting] = useState(null);
  async function submit(e) {
    e.preventDefault();
    const response = await mutation.run(() =>
      api.post("/reviews/", {
        product_id: product._id,
        rating,
        comment: comment.trim() || null,
      }),
    );
    if (response.ok) {
      setComment("");
      resource.reload();
      refreshCatalog?.();
      notify("Đã gửi đánh giá.");
    }
  }
  async function remove() {
    const response = await mutation.run(() =>
      api.delete(`/reviews/${deleting._id}`),
    );
    if (response.ok) {
      setDeleting(null);
      resource.reload();
      refreshCatalog?.();
      notify("Đã xóa đánh giá.");
    }
  }
  const reviews = resource.data?.data || [];
  const totalReviews = Number(resource.data?.total_reviews || 0);
  const avgRating = Number(resource.data?.average_rating || 0);
  const breakdown = resource.data?.rating_breakdown || {};
  const canReview = Boolean(resource.data?.can_review);
  const alreadyReviewed =
    Boolean(resource.data?.already_reviewed) ||
    Boolean(user && reviews.some((review) => review.user_id === user.id));

  return (
    <section className="review-section">
      <div className="panel-title">
        <h2>Đánh giá sản phẩm</h2>
        <span>
          {totalReviews} đánh giá
          {totalReviews > 0 && ` · ${avgRating}/5 sao`}
        </span>
      </div>
      {totalReviews > 0 && (
        <div className="review-summary-card surface-panel">
          <div className="review-score-big">
            <strong>{avgRating}</strong>
            <span>/ 5</span>
            <div className="stars" aria-label={`Trung bình ${avgRating} trên 5 sao`}>
              {Array.from({ length: 5 }, (_, i) => (
                <Star
                  key={i}
                  size={16}
                  fill={i < Math.round(avgRating) ? "currentColor" : "none"}
                />
              ))}
            </div>
            <small>{totalReviews} lượt đánh giá xác thực</small>
          </div>
          <div className="review-bars">
            {[5, 4, 3, 2, 1].map((star) => {
              const count = Number(breakdown[String(star)] || 0);
              const pct = totalReviews > 0 ? Math.round((count / totalReviews) * 100) : 0;
              return (
                <div className="review-bar-row" key={star}>
                  <span>{star} ★</span>
                  <div className="review-bar-track">
                    <div className="review-bar-fill" style={{ width: `${pct}%` }} />
                  </div>
                  <small>{count}</small>
                </div>
              );
            })}
          </div>
        </div>
      )}
      <ResourceState
        resource={resource}
        empty={!reviews.length}
        emptyTitle="Chưa có đánh giá"
        emptyDescription="Bạn có thể đánh giá sau khi mua và nhận sản phẩm."
      >
        <div className="review-list">
          {reviews.map((review) => (
            <article className="review-card" key={review._id}>
              <div>
                <div className="review-author-row">
                  <strong>{review.full_name}</strong>
                  {review.verified_purchase !== false && (
                    <span className="verified-purchase-badge">
                      <CheckCircle2 size={13} /> Đã mua tại PCMaker
                    </span>
                  )}
                </div>
                <span
                  className="stars"
                  aria-label={`${review.rating} trên 5 sao`}
                >
                  {Array.from({ length: 5 }, (_, i) => (
                    <Star
                      key={i}
                      size={15}
                      fill={i < review.rating ? "currentColor" : "none"}
                    />
                  ))}
                </span>
                <p>{review.comment || "Khách hàng đã chấm điểm sản phẩm."}</p>
                <small>{date(review.created_at)}</small>
              </div>
              {(user?.role === "admin" || user?.id === review.user_id) && (
                <button
                  className="icon-button"
                  aria-label="Xóa đánh giá"
                  onClick={() => setDeleting(review)}
                >
                  <Trash2 size={16} />
                </button>
              )}
            </article>
          ))}
        </div>
      </ResourceState>
      {user && resource.loading ? null : user && alreadyReviewed ? (
        <Notice>
          Bạn đã đánh giá sản phẩm này. Xóa đánh giá của mình nếu muốn viết lại.
        </Notice>
      ) : user && !canReview ? (
        <Notice>
          Chỉ khách hàng đã mua và nhận thành công sản phẩm này tại PCMaker mới có thể gửi đánh giá (Verified Purchase).
        </Notice>
      ) : user ? (
        <form
          className="review-form stack-form surface-panel"
          onSubmit={submit}
        >
          <h3>Chia sẻ trải nghiệm của bạn</h3>
          <small>
            Tài khoản của bạn đã mua và nhận sản phẩm này — đánh giá sẽ được gắn nhãn &ldquo;Đã mua tại PCMaker&rdquo;.
          </small>
          <div className="field">
            <label htmlFor="review-rating">Điểm đánh giá ({rating}/5 sao)</label>
            <div className="star-picker-row">
              {[1, 2, 3, 4, 5].map((value) => (
                <button
                  type="button"
                  key={value}
                  className={`star-pick-btn ${value <= rating ? "active" : ""}`}
                  onClick={() => setRating(value)}
                  aria-label={`Chọn ${value} sao`}
                >
                  <Star size={20} fill={value <= rating ? "currentColor" : "none"} />
                </button>
              ))}
              <select
                id="review-rating"
                value={rating}
                onChange={(e) => setRating(Number(e.target.value))}
              >
                {[5, 4, 3, 2, 1].map((value) => (
                  <option value={value} key={value}>
                    {value} sao
                  </option>
                ))}
              </select>
            </div>
          </div>
          <Field id="review-comment" label="Nhận xét thực tế">
            <textarea
              id="review-comment"
              rows={3}
              maxLength={5000}
              placeholder="Chia sẻ về hiệu năng, nhiệt độ, độ ổn định..."
              value={comment}
              onChange={(e) => setComment(e.target.value)}
            />
          </Field>
          {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
          <button className="button button-primary" disabled={mutation.busy}>
            Gửi đánh giá
          </button>
        </form>
      ) : (
        <button className="button button-outline" onClick={() => openLogin()}>
          Đăng nhập để đánh giá
        </button>
      )}
      {deleting && (
        <Dialog title="Xóa đánh giá này?" onClose={() => setDeleting(null)}>
          <p className="dialog-description">
            Đánh giá sẽ bị xóa khỏi sản phẩm.
          </p>
          {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
          <div className="dialog-actions">
            <button
              className="button button-outline"
              onClick={() => setDeleting(null)}
            >
              Giữ lại
            </button>
            <button
              className="button button-primary"
              disabled={mutation.busy}
              onClick={remove}
            >
              Xóa đánh giá
            </button>
          </div>
        </Dialog>
      )}
    </section>
  );
}
function ProductView({ product }) {
  const [photo,setPhoto]=useState(0);
  const { choose, addCart, catalog, compareItems = [], toggleCompare, compareSamePrice } = useApp();
  const [quantity, setQuantity] = useState(1),
    [busy, setBusy] = useState(false),
    [tab, setTab] = useState("specs");
  const isComparing = compareItems.some((item) => item._id === product._id);
  async function add() {
    setBusy(true);
    try {
      await addCart(product, quantity);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="modal-product">
        <div className="product-gallery"><div className="gallery-main"><ProductPhoto key={`${product._id}-${photo}`} product={{...product,images:product.images?.length ? [...product.images.slice(photo),...product.images.slice(0,photo)] : []}} loading="eager" /></div>
          {product.images?.length>1 && <div className="product-thumbnails">{product.images.map((url,i)=><button className={i===photo?"selected":""} key={`${url}-${i}`} aria-label={`Xem ảnh ${i+1}`} aria-pressed={i===photo} onClick={()=>setPhoto(i)}><img src={imageUrl(url)} alt={`Ảnh ${i+1} của ${productName(product)}`}/></button>)}</div>}
        </div>
        <div>
          <div className="section-kicker">PCMAKER / CHI TIẾT</div>
          <h2>{productName(product)}</h2>
          <Stock available={product.stock_quantity > 0}>
            Còn {product.stock_quantity} đơn vị
          </Stock>
          <p>{specSummary(product)}</p>
          <strong className="modal-price">
            {currency(product.best_price)}
          </strong>
          <p className="muted small">
            Mã hàng: {product.sku}
            {!product.images?.length && (
              <>
                {" · "}
                <a href="/image-credits.html" target="_blank" rel="noreferrer">
                  Ảnh minh họa
                </a>
              </>
            )}
          </p>
          <div className="modal-quantity">
            <Field
              id="product-quantity"
              label="Số đơn vị bán"
              type="number"
              min={1}
              max={product.stock_quantity || 1}
              value={quantity}
              onChange={(e) =>
                setQuantity(
                  Math.max(
                    1,
                    Math.min(
                      product.stock_quantity,
                      Number(e.target.value) || 1,
                    ),
                  ),
                )
              }
            />
          </div>
          <div className="product-actions">
            <button
              className="primary"
              disabled={busy || product.stock_quantity <= 0}
              onClick={add}
            >
              <Icon name="cart" size={18} />
              Thêm vào giỏ
            </button>
            <button
              className="outline"
              disabled={busy || product.stock_quantity <= 0}
              onClick={() => choose(product)}
            >
              Chọn để build PC
              <Icon name="arrow" size={16} />
            </button>
            {toggleCompare && (
              <button
                type="button"
                className={`outline ${isComparing ? "selected" : ""}`}
                onClick={() => toggleCompare(product)}
              >
                <Scale size={16} />
                {isComparing ? "Đang so sánh" : "So sánh"}
              </button>
            )}
            {compareSamePrice && (
              <button
                type="button"
                className="outline"
                onClick={() => compareSamePrice(product)}
              >
                <Sparkles size={16} />
                So sánh cùng mức giá
              </button>
            )}
          </div>
        </div>
      </div>
      <div className="tabs" role="tablist" aria-label="Chi tiết sản phẩm">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "specs"}
          className={tab === "specs" ? "selected" : ""}
          onClick={() => setTab("specs")}
        >
          Thông số sản phẩm
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "reviews"}
          className={tab === "reviews" ? "selected" : ""}
          onClick={() => setTab("reviews")}
        >
          Đánh giá ({product.review_count || 0}
          {product.review_count > 0 ? ` · ${product.average_rating}★` : ""})
        </button>
      </div>
      {tab === "specs" ? (
        <>
          <p className="small muted">{product.description}</p>
          <dl className="spec-table">
            {Object.entries(product.specs || {}).map(([key, value]) => (
              <div key={key}>
                <dt>
                  {specLabels[key] ||
                    (
                      catalog.categories.find(
                        (c) => c.slug === product.category_slug,
                      )?.spec_template || []
                    ).find((s) => s.key === key)?.label ||
                    key}
                </dt>
                <dd>
                  {Array.isArray(value) ? value.join(", ") : String(value)}
                </dd>
              </div>
            ))}
          </dl>
          {!Object.keys(product.specs || {}).length && (
            <p className="muted">Thông số chưa được bổ sung.</p>
          )}
        </>
      ) : (
        <Reviews product={product} />
      )}
    </>
  );
}
export default function Product() {
  const { slug } = useParams(),
    navigate = useNavigate(),
    location = useLocation();
  const resource = useResource(`/products/${encodeURIComponent(slug)}`);
  const close = () =>
    location.state?.background
      ? navigate(-1)
      : navigate("/linh-kien", { replace: true });
  return (
    <Dialog
      title="Chi tiết sản phẩm"
      onClose={close}
      className="modal panel"
      showTitle={false}
    >
      <ResourceState resource={resource}>
        {resource.data?.data && (
          <ProductView key={slug} product={resource.data.data} />
        )}
      </ResourceState>
    </Dialog>
  );
}
