import { Alert, Card, Col, Progress, Row, Space, Statistic, Tag, Typography } from "antd";
import { useEffect, useState } from "react";
import { client } from "../api/client";
import type { Dashboard as DashboardType } from "../types";
import { toModuleLabel } from "../utils/labels";

export function Dashboard() {
  const [data, setData] = useState<DashboardType>();

  useEffect(() => {
    client.getDashboard().then(setData);
  }, []);

  if (!data) return <Card loading />;

  const completion = data.today_task_count ? 100 : 0;

  return (
    <Space direction="vertical" size="large" className="page">
      <div>
        <Typography.Title level={2}>学习仪表盘</Typography.Title>
        <Typography.Text type="secondary">{data.user.nickname} 的今日雅思备考概览。</Typography.Text>
      </div>
      <Row gutter={[16, 16]}>
        <Col xs={24} md={12} xl={6}>
          <Card><Statistic title="目标分数" value={data.user.target_score} suffix="/ 9" /></Card>
        </Col>
        <Col xs={24} md={12} xl={6}>
          <Card><Statistic title="当前分数" value={data.user.current_score} suffix="/ 9" /></Card>
        </Col>
        <Col xs={24} md={12} xl={6}>
          <Card><Statistic title="近 7 天学习" value={data.recent_minutes} suffix="分钟" /></Card>
        </Col>
        <Col xs={24} md={12} xl={6}>
          <Card><Statistic title="今日学习记录" value={data.completed_today_count} suffix="条" /></Card>
        </Col>
      </Row>
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={10}>
          <Card title="今日学习状态">
            <Progress percent={completion} />
            <Space wrap className="tagRow">
              {data.weak_modules.map((module) => <Tag color="volcano" key={module}>{toModuleLabel(module)}</Tag>)}
            </Space>
          </Card>
        </Col>
        <Col xs={24} lg={14}>
          <Alert type="info" showIcon message="AI 教练今日建议" description={data.ai_suggestion} />
        </Col>
      </Row>
    </Space>
  );
}
