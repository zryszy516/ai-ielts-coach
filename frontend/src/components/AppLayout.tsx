import { Layout, Menu, Typography } from "antd";
import { BookMarked, BookOpenText, Bot, FilePenLine, History, LayoutDashboard, Mic, UserRound } from "lucide-react";
import { Link, Outlet, useLocation } from "react-router-dom";

const { Header, Content, Sider } = Layout;

const nav = [
  { key: "/", icon: <LayoutDashboard size={18} />, label: <Link to="/">学习仪表盘</Link> },
  { key: "/profile", icon: <UserRound size={18} />, label: <Link to="/profile">用户画像</Link> },
  { key: "/materials", icon: <BookOpenText size={18} />, label: <Link to="/materials">学习资料库</Link> },
  { key: "/speaking", icon: <Mic size={18} />, label: <Link to="/speaking">口语训练</Link> },
  { key: "/writing", icon: <FilePenLine size={18} />, label: <Link to="/writing">写作批改</Link> },
  { key: "/vocabulary", icon: <BookMarked size={18} />, label: <Link to="/vocabulary">词汇记忆</Link> },
  { key: "/history", icon: <History size={18} />, label: <Link to="/history">学习记录</Link> },
  { key: "/coach", icon: <Bot size={18} />, label: <Link to="/coach">AI 教练</Link> }
];

export function AppLayout() {
  const location = useLocation();
  const selected = location.pathname;

  return (
    <Layout className="shell">
      <Sider className="sider" breakpoint="lg" collapsedWidth="0" width={240}>
        <div className="brand">
          <Typography.Title level={4}>AI 雅思教练</Typography.Title>
          <span>AI 学习闭环</span>
        </div>
        <Menu theme="dark" mode="inline" selectedKeys={[selected]} items={nav} />
      </Sider>
      <Layout>
        <Header className="topbar">雅思学习闭环：画像、资料、口语训练、写作批改、记录、词汇、AI 教练。</Header>
        <Content className="content">
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}
