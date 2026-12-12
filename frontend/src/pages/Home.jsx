import { useNavigate } from "react-router-dom";
import { Reveal } from "../components/Motion";
import { Icon } from "../components/FigmaIcon";
import { BuildCard, ProductCard } from "../components/FigmaCards";
import { pcImage, designCategories } from "../lib/figma";
import { ResourceState } from "../components/CommerceUI";
import { useResource } from "../lib/resources";

export default function Home({ catalog, loading, error, retry }) {
  const navigate = useNavigate();
  const go = (p) =>
    navigate(
      {
        home: "/",
        products: "/linh-kien",
        builds: "/pc-build-san",
        builder: "/build-pc",
      }[p],
    );
  const presets = useResource("/prebuilts/");
  const builds = presets.data?.data || [];
  const featured = [
    "CPU-INTEL-12400F",
    "VGA-GIGA-4060-8G",
    "RAM-COR-32G-D4-3200",
    "SSD-SS-980PRO-1TB",
  ];
  const products = featured
    .map((sku) => catalog.products.find((p) => p.sku === sku))
    .filter(Boolean);
  return (
    <main>
      <section className="hero">
        <div className="hero-grid" />
        <div className="hero-photo">
          <img
            src={pcImage}
            fetchPriority="high"
            alt="PC gaming với hệ thống tản nhiệt và ánh sáng RGB"
          />
        </div>
        <div className="hero-content">
          <div className="eyebrow">
            <span /> HIỆU NĂNG CỦA BẠN. DẤU ẤN CỦA BẠN.
          </div>
          <h1>
            PC của bạn.
            <br />
            <span>Theo cách của bạn.</span>
          </h1>
          <p>
            Từ linh kiện đầu tiên đến cỗ máy trong mơ.
            <br />
            Cùng PCMaker tạo nên cấu hình dành riêng cho bạn.
          </p>
          <div className="hero-buttons">
            <button className="primary" onClick={() => go("builder")}>
              <Icon name="spark" size={18} />
              Build PC với AI
              <Icon name="arrow" size={18} />
            </button>
            <button className="outline" onClick={() => go("products")}>
              Khám phá linh kiện
              <Icon name="arrow" size={18} />
            </button>
          </div>
          <div className="hero-proof">
            <div className="avatars">
              <img src="https://i.pravatar.cc/60?img=11" alt="" />
              <img src="https://i.pravatar.cc/60?img=12" alt="" />
              <img src="https://i.pravatar.cc/60?img=13" alt="" />
            </div>
            <div>
              <strong>{catalog.products.length} mã linh kiện</strong>
              <span>Khởi tạo đam mê cùng PCMaker</span>
            </div>
          </div>
        </div>
        <div className="hero-caption">
          <span className="live-dot" /> KHÔNG GIỚI HẠN. CHỈ CÓ KHẢ NĂNG.
        </div>
        <div className="hero-index">
          <span>01</span> / 03 <div />
        </div>
      </section>
      <Reveal className="benefits">
        <div>
          <Icon name="shield" />
          <span>
            Linh kiện chính hãng<strong>An tâm trong từng lựa chọn</strong>
          </span>
        </div>
        <div>
          <Icon name="spark" />
          <span>
            Build thông minh với AI
            <strong>Đúng nhu cầu, tối ưu ngân sách</strong>
          </span>
        </div>
        <div>
          <Icon name="check" />
          <span>
            Kiểm tra tương thích
            <strong>Lắp ráp đồng bộ, hiệu năng ổn định</strong>
          </span>
        </div>
        <div>
          <Icon name="headset" />
          <span>
            Đồng hành cùng bạn
            <strong>Tư vấn tận tâm, hỗ trợ lâu dài</strong>
          </span>
        </div>
      </Reveal>
      <div className="container">
        <Reveal as="section" className="categories-section">
          <div className="section-head">
            <div>
              <div className="section-kicker">
                BẮT ĐẦU TỪ NHỮNG LỰA CHỌN TỐT
              </div>
              <h2>Từng linh kiện. Một cỗ máy.</h2>
            </div>
            <button className="text-link" onClick={() => go("products")}>
              Tất cả linh kiện
              <Icon name="arrow" size={17} />
            </button>
          </div>
          <div className="categories">
            {designCategories.map((c, index) => (
              <Reveal as="button" delay={index * 0.035}
                key={c.name}
                onClick={() => {
                  navigate(`/linh-kien?danh-muc=${c.slug}`);
                }}
              >
                <Icon name={c.icon} size={32} />
                <strong>{c.name}</strong>
                <span>{c.sub}</span>
              </Reveal>
            ))}
          </div>
        </Reveal>
        <Reveal as="section" className="build-section">
          <div className="section-head">
            <div>
              <div className="section-kicker">SẴN SÀNG CHO MỌI THỬ THÁCH</div>
              <h2>
                Cấu hình PC build sẵn<span className="heading-dot">.</span>
              </h2>
              <p>Đã chọn kỹ từng linh kiện. Bạn chỉ việc bật máy và bắt đầu.</p>
            </div>
            <button className="text-link" onClick={() => go("builds")}>
              Xem tất cả cấu hình
              <Icon name="arrow" size={17} />
            </button>
          </div>
          <div className="build-grid">
            <ResourceState
              resource={presets}
              empty={!builds.length}
              emptyTitle="Chưa có cấu hình build sẵn"
              emptyDescription="Bạn có thể tự chọn linh kiện hoặc nhờ AI gợi ý cấu hình."
              action={
                <button className="primary" onClick={() => go("builder")}>
                  Build PC với AI <Icon name="arrow" size={17} />
                </button>
              }
            >
              {builds.map((b, index) => (
                <BuildCard b={b} key={b._id} index={index} />
              ))}
            </ResourceState>
          </div>
        </Reveal>
        <Reveal as="section" className="ai-banner">
          <div className="ai-art">
            <Icon name="spark" size={55} />
            <span className="orbit one" />
            <span className="orbit two" />
          </div>
          <div>
            <div className="section-kicker">TRỢ LÝ BUILD PC CỦA RIÊNG BẠN</div>
            <h2>
              Không cần là chuyên gia.
              <br />
              Chỉ cần biết bạn muốn gì.
            </h2>
            <p>
              Chia sẻ ngân sách và nhu cầu. AI sẽ giúp bạn tìm cấu hình phù hợp.
            </p>
          </div>
          <button className="primary" onClick={() => go("builder")}>
            Thử build với AI
            <Icon name="arrow" size={18} />
          </button>
        </Reveal>
        <section>
          <div className="section-head">
            <div>
              <div className="section-kicker">NÂNG CẤP TRẢI NGHIỆM</div>
              <h2>
                Linh kiện nổi bật<span className="heading-dot">.</span>
              </h2>
            </div>
            <button className="text-link" onClick={() => go("products")}>
              Khám phá thêm
              <Icon name="arrow" size={17} />
            </button>
          </div>
          <div className="build-grid">
            <ResourceState
              resource={{ loading, error, reload: retry }}
              empty={!products.length}
              emptyTitle="Chưa có linh kiện nổi bật"
              emptyDescription="Khám phá danh mục để xem các sản phẩm hiện có."
              action={
                <button className="outline" onClick={() => go("products")}>
                  Khám phá linh kiện
                </button>
              }
            >
              {products.map((p, index) => (
                <ProductCard p={p} key={p._id} index={index} />
              ))}
            </ResourceState>
          </div>
        </section>
        <Reveal as="section" className="guide">
          <div>
            <div className="section-kicker">BUILD ĐÚNG, TRẢI NGHIỆM ĐỈNH</div>
            <h2>
              Cỗ máy tốt bắt đầu
              <br />
              từ một cấu hình đúng.
            </h2>
            <button className="text-link" onClick={() => go("builder")}>
              Bắt đầu cấu hình của bạn
              <Icon name="arrow" size={18} />
            </button>
          </div>
          {[
            [
              "01",
              "Xác định nhu cầu",
              "Gaming, học tập hay sáng tạo? Chọn mục tiêu để đầu tư đúng linh kiện.",
            ],
            [
              "02",
              "Cân đối ngân sách",
              "Ưu tiên hiệu năng cần thiết và dành khoảng trống cho nâng cấp.",
            ],
            [
              "03",
              "Kiểm tra tương thích",
              "Đồng bộ socket, chuẩn RAM và công suất để hệ thống vận hành ổn định.",
            ],
          ].map(([n, t, d]) => (
            <div key={n}>
              <span className="guide-number">{n}</span>
              <h3>{t}</h3>
              <p>{d}</p>
            </div>
          ))}
        </Reveal>
      </div>
    </main>
  );
}
