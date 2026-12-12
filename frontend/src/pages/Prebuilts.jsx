import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { BuildCard, Stock } from "../components/FigmaCards";
import { designCategories, useAddBuild } from "../lib/figma";
import { BuildPhoto } from "../components/BuildPhoto";
import { Icon } from "../components/FigmaIcon";
import { Dialog, Notice } from "../components/UI";
import { PageHeading, ResourceState } from "../components/CommerceUI";
import { useResource } from "../lib/resources";
import { currency, productName, uncheckedLabels } from "../lib/format";
import { useApp } from "../lib/app-context";

function Detail({ b }) {
  const { setItems } = useApp();
  const navigate = useNavigate();
  const { add, busy } = useAddBuild();
  return (
    <>
      <div className="modal-product">
        <BuildPhoto build={b} loading="eager" />
        <div>
          <div className="section-kicker">PCMAKER / CHI TIẾT</div>
          <h2>{b.name}</h2>
          <Stock available={b.available} />
          <p>
            {b.description || "Cấu hình hoàn chỉnh từ kho linh kiện PCMaker."}
          </p>
          <strong className="modal-price">{currency(b.total_price)}</strong>
          <p className="muted small">
            Giá là tổng linh kiện hiện tại.{" "}
            {b.image_kind === "ai"
              ? "Ảnh AI minh họa PC đã lắp, có thể khác chi tiết linh kiện thực tế. Linh kiện chính xác theo danh sách bên dưới."
              : "Ảnh minh họa vỏ máy; linh kiện lắp trong bộ theo danh sách bên dưới."}
          </p>
          <button
            className="primary"
            disabled={!b.available || busy}
            onClick={() => add(b)}
          >
            <Icon name="cart" />
            Thêm cả bộ vào giỏ
          </button>
        </div>
      </div>
      <h3>Thông tin cấu hình</h3>
      {b.items.map((p) => (
        <div className="component-row" key={p._id}>
          <Icon
            name={
              designCategories.find((c) => c.slug === p.category_slug)?.icon ||
              "cpu"
            }
          />
          <div>
            <small>
              {designCategories.find((c) => c.slug === p.category_slug)?.name}
            </small>
            <strong>{productName(p)}</strong>
            <span>{currency(p.best_price)}</span>
          </div>
          <span>
            × {p.quantity}
            {p.category_slug === "ram" ? " bộ" : ""}
          </span>
        </div>
      ))}
      {(b.compatibility.issues || []).map((issue, i) => (
        <Notice
          key={issue.code + i}
          kind={issue.severity === "error" ? "error" : "warning"}
        >
          {issue.message}
        </Notice>
      ))}
      {b.compatibility.unchecked_checks?.length > 0 && (
        <details className="unchecked-details">
          <summary>Thông tin chưa được xác minh</summary>
          {b.compatibility.unchecked_checks.map((key) => (
            <p key={key}>{uncheckedLabels[key] || key}</p>
          ))}
        </details>
      )}
      <button
        className="outline full"
        onClick={() => {
          setItems(
            b.items
              .filter((p) => p.is_active && p.stock_quantity > 0)
              .map((p) => ({
                ...p,
                quantity: Math.min(p.quantity, p.stock_quantity),
              })),
          );
          navigate("/build-pc?che-do=thu-cong");
        }}
      >
        Tùy chỉnh cấu hình
        <Icon name="arrow" />
      </button>
    </>
  );
}
export default function Prebuilts({ detail = false }) {
  const { slug } = useParams(),
    navigate = useNavigate(),
    location = useLocation();
  const resource = useResource(
    detail ? `/prebuilts/${encodeURIComponent(slug)}` : "/prebuilts/",
  );
  if (detail)
    return (
      <Dialog
        title="Chi tiết cấu hình PC"
        showTitle={false}
        className="modal panel"
        onClose={() =>
          location.state?.background
            ? navigate(-1)
            : navigate("/pc-build-san", { replace: true })
        }
      >
        <ResourceState resource={resource}>
          {resource.data?.data && <Detail b={resource.data.data} />}
        </ResourceState>
      </Dialog>
    );
  return (
    <main className="container inner-page">
      <PageHeading title="" />
      <div className="section-head">
        <div>
          <div className="section-kicker">CHỌN CẤU HÌNH. BẮT ĐẦU ĐAM MÊ.</div>
          <h1>PC build sẵn</h1>
          <p>Những cấu hình được cân đối để làm tốt điều bạn cần.</p>
        </div>
        <Link className="outline" to="/build-pc">
          Tự build PC
          <Icon name="arrow" size={17} />
        </Link>
      </div>
      <ResourceState
        resource={resource}
        empty={!resource.data?.data?.length}
        emptyTitle="Chưa có cấu hình build sẵn"
      >
        <div className="build-grid">
          {resource.data?.data?.map((b, index) => (
            <BuildCard b={b} key={b._id} index={index} />
          ))}
        </div>
      </ResourceState>
    </main>
  );
}
