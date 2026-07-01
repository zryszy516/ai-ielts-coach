import { Alert, Card, Col, Row, Space, Typography } from "antd";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { client } from "../api/client";
import type { Analytics as AnalyticsType } from "../types";
import { toModuleLabel } from "../utils/labels";

export function Analytics() {
  const [data, setData] = useState<AnalyticsType>();

  useEffect(() => {
    client.getAnalytics().then(setData);
  }, []);

  if (!data) return <Card loading />;

  return (
    <Space direction="vertical" size="large" className="page">
      <div>
        <Typography.Title level={2}>成长分析</Typography.Title>
        <Typography.Text type="secondary">追踪学习时长、模块覆盖、正确率与阶段建议。</Typography.Text>
      </div>
      <Row gutter={[16, 16]}>
        <Col xs={24} xl={12}>
          <Card title="近 7 天学习活跃度">
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={data.seven_day_activity}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip />
                <Line type="monotone" dataKey="minutes" stroke="#1d5c63" strokeWidth={3} />
              </LineChart>
            </ResponsiveContainer>
          </Card>
        </Col>
        <Col xs={24} xl={12}>
          <Card title="各模块完成任务数">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={data.module_completion.map((item) => ({ ...item, module: toModuleLabel(item.module) }))}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="module" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="count" fill="#d88c4a" />
              </BarChart>
            </ResponsiveContainer>
          </Card>
        </Col>
      </Row>
      <Row gutter={[16, 16]}>
        <Col xs={24} xl={12}>
          <Card title="每日学习时长">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={data.daily_minutes}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="minutes" fill="#4f6f52" />
              </BarChart>
            </ResponsiveContainer>
          </Card>
        </Col>
        <Col xs={24} xl={12}>
          <Card title="各模块平均正确率">
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={data.module_accuracy.map((item) => ({ ...item, module: toModuleLabel(item.module) }))}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="module" />
                <YAxis domain={[0, 100]} />
                <Tooltip />
                <Line type="monotone" dataKey="accuracy" stroke="#6d597a" strokeWidth={3} />
              </LineChart>
            </ResponsiveContainer>
          </Card>
        </Col>
      </Row>
      <Alert type="success" showIcon message="AI 阶段总结" description={data.ai_summary} />
    </Space>
  );
}
