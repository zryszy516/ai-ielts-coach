import { Button, Card, DatePicker, Form, Input, InputNumber, Space, Typography, message } from "antd";
import dayjs from "dayjs";
import { useEffect, useState } from "react";
import { client } from "../api/client";
import { useAppStore } from "../store/appStore";
import type { User } from "../types";

export function Profile() {
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);
  const setUser = useAppStore((state) => state.setUser);
  const [profile, setProfile] = useState<User>();

  useEffect(() => {
    client.getProfile().then((user) => {
      setProfile(user);
      setUser(user);
      form.setFieldsValue({ ...user, exam_date: user.exam_date ? dayjs(user.exam_date) : undefined });
    });
  }, [form, setUser]);

  const save = async (values: any) => {
    if (!profile) return;
    setLoading(true);
    const updated = await client.updateProfile({
      ...profile,
      ...values,
      exam_date: values.exam_date ? values.exam_date.format("YYYY-MM-DD") : null
    });
    setProfile(updated);
    setUser(updated);
    message.success("用户画像已保存");
    setLoading(false);
  };

  return (
    <Space direction="vertical" size="large" className="page">
      <div>
        <Typography.Title level={2}>用户画像</Typography.Title>
        <Typography.Text type="secondary">任务规划器会根据画像选择合适的训练模板。</Typography.Text>
      </div>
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
