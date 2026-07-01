import { Alert, Button, Card, Col, Row, Space, Statistic, Tag, Typography, message } from "antd";
import { Play } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { client } from "../api/client";
import type { Dashboard as DashboardType } from "../types";
import { toModuleLabel } from "../utils/labels";

const statusText = {
  not_started: "今日未开始",
  in_progress: "训练中",
  completed: "今日已完成",
  interrupted: "今日已中断"
};

const statusColor = {
  not_started: "default",
  in_progress: "blue",
  completed: "green",
  interrupted: "orange"
};

export function Dashboard() {
  const [data, setData] = useState<DashboardType>();
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const load = () => client.getDashboard().then(setData);

  useEffect(() => {
    load();
  }, []);

  const startFocus = async () => {
    setLoading(true);
    try {
      await client.startDailyFocus();
      navigate("/speaking?daily=1");
    } catch {
      message.error("今日学习启动失败，请稍后重试");
    } finally {
      setLoading(false);
    }
  };

  if (!data) return <Card loading />;

  const focus = data.daily_focus;
  const done = focus.status === "completed";

  return (
    <Space direction="vertical" size="large" className="page">
      <div className="pageTitleRow">
        <div>
          <Typography.Title level={2}>今日学习房间</Typography.Title>
          <Typography.Text type="secondary">{data.user.nickname}，今天只先完成一个 15 分钟训练。</Typography.Text>
        </div>
        <Tag color={statusColor[focus.status]}>{statusText[focus.status]}</Tag>
      </div>

      <Card className="dailyFocusHero">
        <Space direction="vertical" size="large" className="wide">
          <div>
            <Typography.Title level={3}>{focus.title}</Typography.Title>
            <Typography.Text type="secondary">目标不是多学，而是今天必须开始并完成一个最小训练闭环。</Typography.Text>
          </div>
          <Space wrap>
            <Button type="primary" size="large" icon={<Play size={18} />} onClick={startFocus} loading={loading} disabled={done}>
              {done ? "今日已完成" : focus.status === "in_progress" ? "继续今日训练" : "开始今日学习"}
            </Button>
            <Tag color="blue">{focus.planned_minutes} 分钟</Tag>
            <Tag>{toModuleLabel(focus.module)}</Tag>
          </Space>
          {focus.status === "interrupted" ? (
            <Alert type="warning" showIcon message="今天已经中断过一次" description="不用补很多，重新开始这一个 15 分钟训练就够了。" />
          ) : null}
          {done ? (
            <Alert type="success" showIcon message="今天的最小学习闭环已完成" description="连续天数已经更新。明天回来继续保持就行。" />
          ) : null}
        </Space>
      </Card>

      <Row gutter={[16, 16]}>
        <Col xs={24} md={8}>
          <Card><Statistic title="连续完成" value={focus.streak_days} suffix="天" /></Card>
        </Col>
        <Col xs={24} md={8}>
          <Card><Statistic title="本周完成" value={focus.week_completed_count} suffix="次" /></Card>
        </Col>
        <Col xs={24} md={8}>
          <Card><Statistic title="近 7 天学习" value={data.recent_minutes} suffix="分钟" /></Card>
        </Col>
      </Row>

      <Alert type="info" showIcon message="AI 督学提醒" description={data.ai_suggestion} />
    </Space>
  );
}
