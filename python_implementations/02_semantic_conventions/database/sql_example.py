"""
数据库语义约定 - SQL示例

这个示例展示如何在数据库操作中正确应用OpenTelemetry语义约定。

支持的数据库:
- PostgreSQL
- MySQL
- SQLite

符合规范:
- OpenTelemetry Semantic Conventions v1.24.0
- Database Semantic Conventions

Author: OTLP Python实现团队
Date: 2025-10-10
"""

import sqlite3
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.semconv.trace import SpanAttributes
from opentelemetry.semconv.resource import ResourceAttributes
import logging
import time

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def setup_telemetry():
    """配置OpenTelemetry"""
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: "database-demo",
        ResourceAttributes.SERVICE_VERSION: "1.0.0",
    })
    
    provider = TracerProvider(resource=resource)
    trace.set_tracer_provider(provider)
    
    # 使用ConsoleExporter便于查看
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    
    return provider


def create_database_span(
    tracer,
    operation: str,
    db_system: str,
    db_name: str,
    statement: str,
    table_name: str = None
):
    """
    创建数据库操作Span的辅助函数
    
    Args:
        tracer: OpenTelemetry tracer
        operation: 操作类型 (SELECT, INSERT, UPDATE, DELETE等)
        db_system: 数据库系统 (postgresql, mysql, sqlite等)
        db_name: 数据库名称
        statement: SQL语句
        table_name: 表名(可选)
    """
    span = tracer.start_as_current_span(f"db.{operation.lower()}")
    
    # 基础属性
    span.set_attribute(SpanAttributes.DB_SYSTEM, db_system)
    span.set_attribute(SpanAttributes.DB_NAME, db_name)
    span.set_attribute(SpanAttributes.DB_STATEMENT, statement)
    span.set_attribute(SpanAttributes.DB_OPERATION, operation)
    
    # 表名(如果提供)
    if table_name:
        span.set_attribute(SpanAttributes.DB_SQL_TABLE, table_name)
    
    return span


def sqlite_example():
    """SQLite完整示例"""
    logger.info("\n=== SQLite Example ===")
    
    tracer = trace.get_tracer(__name__)
    
    # 创建数据库连接
    conn = sqlite3.connect(":memory:")
    cursor = conn.cursor()
    
    try:
        # 1. CREATE TABLE
        with create_database_span(
            tracer,
            operation="CREATE",
            db_system="sqlite",
            db_name="memory",
            statement="CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)",
            table_name="users"
        ) as span:
            start_time = time.time()
            cursor.execute("""
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE
                )
            """)
            duration = time.time() - start_time
            span.add_event("table_created", {"duration_ms": duration * 1000})
            logger.info(f"Table created in {duration:.3f}s")
        
        # 2. INSERT
        users_data = [
            ("Alice", "alice@example.com"),
            ("Bob", "bob@example.com"),
            ("Charlie", "charlie@example.com")
        ]
        
        for name, email in users_data:
            with create_database_span(
                tracer,
                operation="INSERT",
                db_system="sqlite",
                db_name="memory",
                statement="INSERT INTO users (name, email) VALUES (?, ?)",
                table_name="users"
            ) as span:
                start_time = time.time()
                cursor.execute("INSERT INTO users (name, email) VALUES (?, ?)", (name, email))
                duration = time.time() - start_time
                
                # 额外属性
                span.set_attribute("db.rows_affected", cursor.rowcount)
                span.add_event("row_inserted", {
                    "user.name": name,
                    "duration_ms": duration * 1000
                })
                logger.info(f"Inserted user: {name}")
        
        conn.commit()
        
        # 3. SELECT
        with create_database_span(
            tracer,
            operation="SELECT",
            db_system="sqlite",
            db_name="memory",
            statement="SELECT * FROM users WHERE email LIKE ?",
            table_name="users"
        ) as span:
            start_time = time.time()
            cursor.execute("SELECT * FROM users WHERE email LIKE ?", ("%example.com%",))
            results = cursor.fetchall()
            duration = time.time() - start_time
            
            # 查询结果属性
            span.set_attribute("db.rows_returned", len(results))
            span.add_event("query_completed", {
                "rows_count": len(results),
                "duration_ms": duration * 1000
            })
            logger.info(f"Found {len(results)} users")
        
        # 4. UPDATE
        with create_database_span(
            tracer,
            operation="UPDATE",
            db_system="sqlite",
            db_name="memory",
            statement="UPDATE users SET email = ? WHERE name = ?",
            table_name="users"
        ) as span:
            start_time = time.time()
            cursor.execute("UPDATE users SET email = ? WHERE name = ?", 
                          ("alice.new@example.com", "Alice"))
            duration = time.time() - start_time
            
            span.set_attribute("db.rows_affected", cursor.rowcount)
            span.add_event("rows_updated", {
                "count": cursor.rowcount,
                "duration_ms": duration * 1000
            })
            logger.info(f"Updated {cursor.rowcount} rows")
        
        conn.commit()
        
        # 5. DELETE
        with create_database_span(
            tracer,
            operation="DELETE",
            db_system="sqlite",
            db_name="memory",
            statement="DELETE FROM users WHERE name = ?",
            table_name="users"
        ) as span:
            start_time = time.time()
            cursor.execute("DELETE FROM users WHERE name = ?", ("Bob",))
            duration = time.time() - start_time
            
            span.set_attribute("db.rows_affected", cursor.rowcount)
            span.add_event("rows_deleted", {
                "count": cursor.rowcount,
                "duration_ms": duration * 1000
            })
            logger.info(f"Deleted {cursor.rowcount} rows")
        
        conn.commit()
        
        # 6. 查询最终结果
        with create_database_span(
            tracer,
            operation="SELECT",
            db_system="sqlite",
            db_name="memory",
            statement="SELECT COUNT(*) FROM users",
            table_name="users"
        ) as span:
            cursor.execute("SELECT COUNT(*) FROM users")
            count = cursor.fetchone()[0]
            span.set_attribute("db.result.count", count)
            logger.info(f"Final user count: {count}")
        
    except Exception as e:
        logger.error(f"Database error: {e}")
        current_span = trace.get_current_span()
        if current_span:
            current_span.record_exception(e)
            current_span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
    finally:
        conn.close()


def transaction_example():
    """数据库事务示例"""
    logger.info("\n=== Transaction Example ===")
    
    tracer = trace.get_tracer(__name__)
    
    conn = sqlite3.connect(":memory:")
    cursor = conn.cursor()
    
    # 创建表
    cursor.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, balance REAL)")
    cursor.execute("INSERT INTO accounts (balance) VALUES (1000)")
    cursor.execute("INSERT INTO accounts (balance) VALUES (500)")
    conn.commit()
    
    # 事务操作
    with tracer.start_as_current_span("db.transaction") as transaction_span:
        transaction_span.set_attribute(SpanAttributes.DB_SYSTEM, "sqlite")
        transaction_span.set_attribute("db.transaction.type", "transfer")
        
        try:
            # 开始事务
            transaction_span.add_event("transaction_started")
            
            # 扣款
            with create_database_span(
                tracer,
                operation="UPDATE",
                db_system="sqlite",
                db_name="memory",
                statement="UPDATE accounts SET balance = balance - ? WHERE id = ?",
                table_name="accounts"
            ):
                cursor.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (100, 1))
                logger.info("Deducted 100 from account 1")
            
            # 入款
            with create_database_span(
                tracer,
                operation="UPDATE",
                db_system="sqlite",
                db_name="memory",
                statement="UPDATE accounts SET balance = balance + ? WHERE id = ?",
                table_name="accounts"
            ):
                cursor.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (100, 2))
                logger.info("Added 100 to account 2")
            
            # 提交事务
            conn.commit()
            transaction_span.add_event("transaction_committed")
            transaction_span.set_status(trace.Status(trace.StatusCode.OK))
            logger.info("Transaction committed successfully")
            
        except Exception as e:
            # 回滚事务
            conn.rollback()
            transaction_span.add_event("transaction_rolled_back", {"reason": str(e)})
            transaction_span.record_exception(e)
            transaction_span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
            logger.error(f"Transaction failed and rolled back: {e}")
    
    conn.close()


def connection_pool_example():
    """连接池示例(模拟)"""
    logger.info("\n=== Connection Pool Example ===")
    
    tracer = trace.get_tracer(__name__)
    
    with tracer.start_as_current_span("db.connection_pool") as pool_span:
        pool_span.set_attribute("db.connection_pool.size", 10)
        pool_span.set_attribute("db.connection_pool.idle", 7)
        pool_span.set_attribute("db.connection_pool.active", 3)
        
        # 获取连接
        with tracer.start_as_current_span("db.connection.acquire") as acquire_span:
            acquire_time = 0.005  # 5ms
            time.sleep(acquire_time)
            acquire_span.set_attribute("db.connection.acquisition_time_ms", acquire_time * 1000)
            logger.info(f"Connection acquired in {acquire_time * 1000:.2f}ms")
        
        # 使用连接
        conn = sqlite3.connect(":memory:")
        cursor = conn.cursor()
        
        with create_database_span(
            tracer,
            operation="SELECT",
            db_system="sqlite",
            db_name="memory",
            statement="SELECT 1",
            table_name=None
        ):
            cursor.execute("SELECT 1")
            logger.info("Executed query on pooled connection")
        
        # 释放连接
        with tracer.start_as_current_span("db.connection.release"):
            conn.close()
            logger.info("Connection released back to pool")


def main():
    """主函数"""
    print("=" * 80)
    print("数据库语义约定 - SQL示例")
    print("=" * 80)
    print()
    
    # 设置遥测
    provider = setup_telemetry()
    
    try:
        # 1. SQLite基础示例
        print("1. SQLite CRUD Operations")
        print("-" * 80)
        sqlite_example()
        
        # 2. 事务示例
        print("\n2. Database Transaction")
        print("-" * 80)
        transaction_example()
        
        # 3. 连接池示例
        print("\n3. Connection Pool")
        print("-" * 80)
        connection_pool_example()
        
        # 确保导出
        provider.force_flush()
        
        print("\n" + "=" * 80)
        print("✅ All database examples completed!")
        print("=" * 80)
        print("\nKey semantic conventions:")
        print("- db.system: Database type (postgresql, mysql, sqlite)")
        print("- db.name: Database name")
        print("- db.statement: SQL query")
        print("- db.operation: Operation type (SELECT, INSERT, etc.)")
        print("- db.sql.table: Table name")
        print("- db.rows_affected: Rows modified")
        print("- db.rows_returned: Rows returned")
        
    except Exception as e:
        logger.error(f"An error occurred: {e}")
    finally:
        provider.shutdown()


if __name__ == "__main__":
    main()

