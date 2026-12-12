import { Link } from "react-router-dom";
import { date, useResource } from "../lib/resources";
import { AccountLayout, ResourceState } from "../components/CommerceUI";
export default function AIHistory() {
  const resource = useResource("/ai/conversations");
  const rows = resource.data?.data || [];
  return (
    <AccountLayout
      title="Lịch sử tư vấn AI"
      description="Xem lại yêu cầu và những cấu hình AI đã tư vấn."
    >
      <ResourceState
        resource={resource}
        empty={!rows.length}
        emptyTitle="Chưa có cuộc tư vấn"
        emptyDescription="Dùng AI Builder khi đăng nhập để lưu lịch sử vào tài khoản."
        action={
          <Link className="button button-primary" to="/build-pc">
            Build PC với AI
          </Link>
        }
      >
        <div className="records-list">
          {rows.map((row) => (
            <details className="conversation-card" key={row._id}>
              <summary>
                <strong>
                  {row.title ||
                    row.messages
                      .find((m) => m.role === "user")
                      ?.content?.slice(0, 100) ||
                    "Tư vấn cấu hình PC"}
                </strong>
                <small>{date(row.updated_at || row.created_at)}</small>
              </summary>
              <div className="conversation-messages">
                {row.messages.map((message, i) => (
                  <div
                    key={i}
                    className={`conversation-message ${message.role === "user" ? "from-user" : ""}`}
                  >
                    <strong>
                      {message.role === "user" ? "Bạn" : "PCMaker AI"}
                    </strong>
                    <p>{message.content}</p>
                  </div>
                ))}
              </div>
              <Link
                to={`/build-pc?hoi-thoai=${row._id}`}
                className="button button-outline"
              >
                Tiếp tục tư vấn
              </Link>
            </details>
          ))}
        </div>
      </ResourceState>
    </AccountLayout>
  );
}
