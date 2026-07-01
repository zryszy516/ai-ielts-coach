import { Alert, Button, Card, Checkbox, DatePicker, Empty, Form, Input, InputNumber, List, Space, Tag, Typography, message } from "antd";
import dayjs from "dayjs";
import { useEffect, useState } from "react";
import { client } from "../api/client";
import { useAppStore } from "../store/appStore";
import type { ProgressAssessment, User } from "../types";

export function Profile() {
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);
  const [assessmentLoading, setAssessmentLoading] = useState(false);
  const [applyLoading, setApplyLoading] = useState(false);
  const setUser = useAppStore((state) => state.setUser);
  const [profile, setProfile] = useState<User>();
  const [assessment, setAssessment] = useState<ProgressAssessment>();
  const [selectedModules, setSelectedModules] = useState<string[]>([]);

  const syncProfile = (user: User) => {
    setProfile(user);
    setUser(user);
    form.setFieldsValue({ ...user, exam_date: user.exam_date ? dayjs(user.exam_date) : undefined });
  };

  useEffect(() => {
    client.getProfile().then(syncProfile);
  }, []);

  const save = async (values: any) => {
    if (!profile) return;
    setLoading(true);
    try {
      const updated = await client.updateProfile({
        ...profile,
        ...values,
        exam_date: values.exam_date ? values.exam_date.format("YYYY-MM-DD") : null
      });
      syncProfile(updated);
      message.success("用户画像已保存");
    } finally {
      setLoading(false);
    }
  };

  const runAssessment = async () => {
    setAssessmentLoading(true);
    try {
      const result = await client.getProfileAssessment();
      setAssessment(result);
      setSelectedModules(result.suggestions.filter((item) => item.should_update).map((item) => item.module));
      if (!result.suggestions.length) {
        message.info("最近记录还不够，暂时无法形成可靠画像建议");
      }
    } finally {
      setAssessmentLoading(false);
    }
  };

  const applyAssessment = async () => {
    setApplyLoading(true);
    try {
      const updated = await client.applyProfileAssessment(selectedModules);
      syncProfile(updated);
      message.success("用户画像已根据已选择建议更新");
      await runAssessment();
    } finally {
      setApplyLoading(false);
    }
  };

  return (
    <Space direction="vertical" size="large" className="page">
      <div>
        <Typography.Title level={2}>用户画像</Typography.Title>
        <Typography.Text type="secondary">任务规划器会根据画像选择合适的训练模板。</Typography.Text>
      </div>
      <Card title="能力评估">
        <Space direction="vertical" size="middle" className="wide">
          <Alert
            type="info"
            showIcon
            message="AI 会读取最近 30 天的学习记录、作文批改和背词记录，给出是否调整画像分数的建议。最终是否更新由你确认。"
          />
          <Space>
            <Button onClick={runAssessment} loading={assessmentLoading}>生成能力评估</Button>
            <Button
              type="primary"
              onClick={applyAssessment}
              loading={applyLoading}
              disabled={!selectedModules.length}
            >
              确认更新画像
            </Button>
          </Space>
          {assessment ? (
            assessment.suggestions.length ? (
              <List
                dataSource={assessment.suggestions}
                renderItem={(item) => (
                  <List.Item>
                    <Space direction="vertical" size={6} className="wide">
                      <Space wrap>
                        {item.should_update ? (
                          <Checkbox
                            checked={selectedModules.includes(item.module)}
                            onChange={(event) => {
                              setSelectedModules((current) =>
                                event.target.checked
                                  ? [...new Set([...current, item.module])]
                                  : current.filter((module) => module !== item.module)
                              );
                            }}
                          />
                        ) : null}
                        <Typography.Text strong>{item.label}</Typography.Text>
                        <Tag color={item.confidence === "high" ? "green" : item.confidence === "medium" ? "blue" : "default"}>
                          {item.confidence === "high" ? "高置信" : item.confidence === "medium" ? "中置信" : "低置信"}
                        </Tag>
                        {item.current_score !== null && item.current_score !== undefined ? (
                          <Tag>
                            {item.current_score}
                            {item.suggested_score !== null && item.suggested_score !== undefined ? ` -> ${item.suggested_score}` : ""}
                          </Tag>
                        ) : null}
                        {!item.should_update ? <Tag>仅观察</Tag> : null}
                      </Space>
                      <Typography.Text>{item.evidence}</Typography.Text>
                      <Typography.Text type="secondary">{item.reason}</Typography.Text>
                    </Space>
                  </List.Item>
                )}
              />
            ) : (
              <Empty description="最近记录不足，先积累几次学习记录或作文批改后再评估" />
            )
          ) : null}
        </Space>
      </Card>
      <Card>
        <Form layout="vertical" form={form} onFinish={save}>
          <div className="formGrid">
            <Form.Item label="昵称" name="nickname" rules={[{ required: true }]}>
              <Input />
            </Form.Item>
            <Form.Item label="考试日期" name="exam_date">
              <DatePicker className="wide" />
            </Form.Item>
            <Form.Item label="当前雅思总分" name="current_score">
              <InputNumber min={0} max={9} step={0.5} className="wide" />
            </Form.Item>
            <Form.Item label="目标雅思总分" name="target_score">
              <InputNumber min={0} max={9} step={0.5} className="wide" />
            </Form.Item>
            <Form.Item label="听力" name="listening_score">
              <InputNumber min={0} max={9} step={0.5} className="wide" />
            </Form.Item>
            <Form.Item label="阅读" name="reading_score">
              <InputNumber min={0} max={9} step={0.5} className="wide" />
            </Form.Item>
            <Form.Item label="写作" name="writing_score">
              <InputNumber min={0} max={9} step={0.5} className="wide" />
            </Form.Item>
            <Form.Item label="口语" name="speaking_score">
              <InputNumber min={0} max={9} step={0.5} className="wide" />
            </Form.Item>
            <Form.Item label="每日可学习时间（分钟）" name="daily_study_minutes">
              <InputNumber min={15} max={600} className="wide" />
            </Form.Item>
            <Form.Item label="薄弱模块" name="weak_modules">
              <Input placeholder="写作,口语" />
            </Form.Item>
          </div>
          <Form.Item label="学习偏好" name="preferences">
            <Input.TextArea rows={4} />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={loading}>保存画像</Button>
        </Form>
      </Card>
    </Space>
  );
}
