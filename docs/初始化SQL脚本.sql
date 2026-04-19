-- =============================================
-- 自查自纠规则程序 数据库初始化脚本
-- 在存数数据库中执行
-- =============================================

-- 1. 任务表
IF NOT EXISTS (SELECT 1 FROM sysobjects WHERE name='zczj_task' AND xtype='U')
CREATE TABLE zczj_task
(
    id          INT           NOT NULL IDENTITY(1,1) CONSTRAINT PK_zczj_task PRIMARY KEY,
    task_name   NVARCHAR(100) NOT NULL,
    em_s        DATETIME      NOT NULL,
    em_e        DATETIME      NOT NULL,
    create_time DATETIME      DEFAULT GETDATE()
);
GO

-- 2. 条目库表
IF NOT EXISTS (SELECT 1 FROM sysobjects WHERE name='zczj_item_lib' AND xtype='U')
CREATE TABLE zczj_item_lib
(
    id         INT            NOT NULL IDENTITY(1,1) CONSTRAINT PK_zczj_item_lib PRIMARY KEY,
    task_id    INT            NOT NULL,
    seq_no     INT            NOT NULL,
    domain     NVARCHAR(MAX)  NOT NULL,
    domain_seq INT            NOT NULL,
    problem    NVARCHAR(MAX)  NOT NULL
);
GO
IF NOT EXISTS (SELECT 1 FROM sysindexes WHERE name='IX_zczj_item_lib_task')
    CREATE INDEX IX_zczj_item_lib_task ON zczj_item_lib(task_id);
GO

-- 3. 物价库表
IF NOT EXISTS (SELECT 1 FROM sysobjects WHERE name='zczj_price_lib' AND xtype='U')
CREATE TABLE zczj_price_lib
(
    id          INT            NOT NULL IDENTITY(1,1) CONSTRAINT PK_zczj_price_lib PRIMARY KEY,
    charge_code NVARCHAR(20)   NOT NULL,
    charge_name NVARCHAR(200)  NOT NULL,
    pinyin_code NVARCHAR(100)  NULL
);
GO

-- 4. 取数规则 SQL 配置表
IF NOT EXISTS (SELECT 1 FROM sysobjects WHERE name='zczj_rule_sql_config' AND xtype='U')
CREATE TABLE zczj_rule_sql_config
(
    id        INT            NOT NULL IDENTITY(1,1) CONSTRAINT PK_zczj_rule_sql_config PRIMARY KEY,
    flag      NVARCHAR(2)    NOT NULL UNIQUE,
    rule_name NVARCHAR(100)  NOT NULL,
    zy_sql    NVARCHAR(MAX)  NULL,
    mz_sql    NVARCHAR(MAX)  NULL,
    jz_sql    NVARCHAR(MAX)  NULL
);
GO

-- 5. 规则运行结果记录表
IF NOT EXISTS (SELECT 1 FROM sysobjects WHERE name='zczj_rule_result' AND xtype='U')
CREATE TABLE zczj_rule_result
(
    id          INT          NOT NULL,
    em_s        DATETIME     NULL,
    em_e        DATETIME     NULL,
    cc          DECIMAL(18)  NULL,
    create_time DATETIME     DEFAULT GETDATE(),
    flag        VARCHAR(2)   NULL,
    CONSTRAINT PK_zczj_rule_result PRIMARY KEY (id, flag)
);
GO

-- 6. 修改 zczj_rule_base：新增字段（若表已存在）
IF EXISTS (SELECT 1 FROM sysobjects WHERE name='zczj_rule_base' AND xtype='U')
BEGIN
    IF NOT EXISTS (SELECT 1 FROM syscolumns WHERE id=OBJECT_ID('zczj_rule_base') AND name='task_id')
        ALTER TABLE zczj_rule_base ADD task_id INT NULL;
    IF NOT EXISTS (SELECT 1 FROM syscolumns WHERE id=OBJECT_ID('zczj_rule_base') AND name='item_id')
        ALTER TABLE zczj_rule_base ADD item_id INT NULL;
    IF NOT EXISTS (SELECT 1 FROM syscolumns WHERE id=OBJECT_ID('zczj_rule_base') AND name='scope')
        ALTER TABLE zczj_rule_base ADD scope NVARCHAR(20) NULL;
END
ELSE
BEGIN
    CREATE TABLE zczj_rule_base
    (
        id        INT           NOT NULL CONSTRAINT PK__zczj_rul__3213E83FCDB15D0A PRIMARY KEY,
        task_id   INT           NULL,
        item_id   INT           NULL,
        ltype     NVARCHAR(100) NOT NULL,
        itype     NVARCHAR(100) NULL,
        flag      NVARCHAR(2)   NOT NULL,
        codeA     NVARCHAR(500) NULL,
        nameA     NVARCHAR(500) NULL,
        codeB     NVARCHAR(500) NULL,
        nameB     NVARCHAR(500) NULL,
        num       INT           NULL,
        dept_code NVARCHAR(7)   NULL,
        scope     NVARCHAR(20)  NULL
    );
END
GO

-- 7. 初始化规则类型数据
IF NOT EXISTS (SELECT 1 FROM zczj_rule_sql_config)
BEGIN
    INSERT INTO zczj_rule_sql_config (flag, rule_name) VALUES
    ('1',  N'提取1日内收费次数大于数量'),
    ('2',  N'收取收费A且年龄大于数量'),
    ('3',  N'收费天数大于数量'),
    ('4',  N'提取1日内收费金额大于数量'),
    ('5',  N'收取A没有收取B'),
    ('6',  N'收取A没有收取B（前4位）'),
    ('7',  N'收取费用A且不是B科室的病人'),
    ('8',  N'同一天收取收费A与B'),
    ('9',  N'同一天收取收费A与B且执行科室相同'),
    ('10', N'同一天收取收费A与B且执行科室相同（前2位）'),
    ('11', N'同一时间收取收费A与B且执行科室相同（药品）'),
    ('12', N'同一时间收取收费A与B且执行科室相同（收费）'),
    ('13', N'收取A没有收取B（耗材前15位判断）'),
    ('14', N'重复收费：同一时间段同执行科室（1小时）'),
    ('15', N'同一时间收费数量大于指定数量'),
    ('16', N'住院周期收费数量大于指定数量'),
    ('17', N'同一身份证下90天内收费大于1'),
    ('19', N'提取1日内A收费次数比B大指定数量'),
    ('20', N'限性别使用收费');
END
GO

-- 注意：身份标记映射（responce_type）已改为直接读取取数库中的 zd_responce_type 表
-- 表结构：code char(2), name varchar(16), py_code char(8), d_code char(8), responce_group char(2)
-- 无需在存数库中维护 zczj_responce_type_map 表

PRINT N'初始化完成';
GO
