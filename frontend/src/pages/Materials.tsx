import { Button, Card, Form, Input, Select, Space, Tag, Typography, message } from "antd";
import { useEffect, useState } from "react";
import { client } from "../api/client";
import type { LearningMaterial } from "../types";
import { moduleLabel, toModuleLabel } from "../utils/labels";

const modules = ["Writing", "Speaking", "Reading", "Listening", "Vocabulary"];
const materialTypes = ["评分标准", "题型策略", "训练策略", "范文结构", "自定义资料"];

export function Materials() {
  const [form] = Form.useForm();
  const [materials, setMaterials] = useState<LearningMaterial[]>([]);
  const [module, setModule] = useState<string>();
  const [loading, setLoading] = useState(false);

  const load = () => client.getMaterials({ module }).then(setMaterials);

  useEffect(() => {
    load();
  }, [module]);

  const create = async (values: any) => {
    setLoading(true);
    try {
      await client.createMaterial({ ...values, source: values.source ?? "", is_active: true });
      message.success("资料已导入并切片");
      form.resetFields();
      await load();
    } finally {
      setLoading(false);
    }
  };

  return (
    <Space direction="vertical" size="large" className="page">
      <div className="pageTitleRow">
        <div>
          <Typography.Title level={2}>学习资料库</Typography.Title>
          <Typography.Text type="secondary">资料会被切片检索，并注入 AI 教练上下文。</Typography.Text>
        </div>
        <Select
          allowClear
          placeholder="筛选模块"
          value={module}
          onChange={setModule}
          options={modules.map((item) => ({ value: item, label: moduleLabel[item] }))}
          style={{ width: 160 }}
        />
      </div>

      <Card title="导入资料">
        <Form layout="vertical" form={form} onFinish={create} initialValues={{ module: "Writing", material_type: "自定义资料" }}>
          <div className="formGrid">
            <Form.Item label="标题" name="title" rules={[{ required: true }]}>
              <Input placeholder="例如：Task 2 观点展开笔记" />
            </Form.Item>
            <Form.Item label="模块" name="module" rules={[{ required: true }]}>
              <Select options={modules.map((item) => ({ value: item, label: moduleLabel[item] }))} />
            </Form.Item>
            <Form.Item label="资料类型" name="material_type" rules={[{ required: true }]}>
              <Select options={materialTypes.map((item) => ({ value: item, label: item }))} />
            </Form.Item>
            <Form.Item label="来源" name="source">
              <Input placeholder="官方资料 / 自整理 / 网课笔记" />
            </Form.Item>
          </div>
          <Form.Item label="资料内容" name="content" rules={[{ required: true }]}>
            <Input.TextArea rows={6} placeholder="粘贴评分标准、题型策略、笔记或范文结构..." />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={loading}>保存到资料库</Button>
        </Form>
      </Card>

      <Space direction="vertical" size="middle" className="page">
        {materials.map((material) => (
          <Card key={material.id}>
            <div className="taskHeader">
              <div>
                <Typography.Title level={4}>{material.title}</Typography.Title>
                <Space wrap>
                  <Tag color="blue">{toModuleLabel(material.module)}</Tag>
                  <Tag>{material.material_type}</Tag>
                  <Tag>{material.chunks.length} 个切片</Tag>
                  {material.is_active && <Tag color="green">已启用</Tag>}
                </Space>
              </div>
              <Typography.Text type="secondary">{material.source || "未填写来源"}</Typography.Text>
            </div>
            <p className="materialPreview">{material.content}</p>
          </Card>
        ))}
      </Space>
    </Space>
  );
}
