"""
测试敏感数据过滤器

测试数据掩码和过滤功能。
"""

import pytest
import sys
import os
import re

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))


class TestEmailMasking:
    """测试邮箱掩码"""
    
    @pytest.mark.unit
    def test_mask_simple_email(self):
        """测试简单邮箱掩码"""
        try:
            from python_implementations.07_security_compliance.01_data_masking.sensitive_data_filter import SensitiveDataFilter
            
            filter = SensitiveDataFilter(mask_email=True)
            result = filter.mask_string("user@example.com")
            
            # 验证邮箱已被掩码
            assert result != "user@example.com"
            assert "@" in result
            assert result.endswith("example.com") or "***" in result
        except ImportError:
            pytest.skip("SensitiveDataFilter not found")
    
    @pytest.mark.unit
    def test_mask_multiple_emails(self):
        """测试多个邮箱掩码"""
        try:
            from python_implementations.07_security_compliance.01_data_masking.sensitive_data_filter import SensitiveDataFilter
            
            filter = SensitiveDataFilter(mask_email=True)
            text = "Contact: john@example.com or jane@test.org"
            result = filter.mask_string(text)
            
            # 验证所有邮箱都被掩码
            assert "john@example.com" not in result
            assert "jane@test.org" not in result
        except ImportError:
            pytest.skip("SensitiveDataFilter not found")
    
    @pytest.mark.unit
    def test_email_pattern(self):
        """测试邮箱正则表达式模式"""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        
        # 有效邮箱
        assert re.search(email_pattern, "user@example.com")
        assert re.search(email_pattern, "john.doe+tag@test.co.uk")
        
        # 无效邮箱
        assert not re.search(email_pattern, "@example.com")
        assert not re.search(email_pattern, "user@")


class TestCreditCardMasking:
    """测试信用卡掩码"""
    
    @pytest.mark.unit
    def test_mask_credit_card(self):
        """测试信用卡掩码"""
        try:
            from python_implementations.07_security_compliance.01_data_masking.sensitive_data_filter import SensitiveDataFilter
            
            filter = SensitiveDataFilter(mask_credit_card=True)
            result = filter.mask_string("1234-5678-9012-3456")
            
            # 验证卡号已被掩码
            assert result != "1234-5678-9012-3456"
            assert result.endswith("3456") or "****" in result
        except ImportError:
            pytest.skip("SensitiveDataFilter not found")
    
    @pytest.mark.unit
    def test_mask_credit_card_no_dash(self):
        """测试无破折号的信用卡掩码"""
        try:
            from python_implementations.07_security_compliance.01_data_masking.sensitive_data_filter import SensitiveDataFilter
            
            filter = SensitiveDataFilter(mask_credit_card=True)
            result = filter.mask_string("1234567890123456")
            
            # 验证卡号已被掩码
            assert result != "1234567890123456"
        except ImportError:
            pytest.skip("SensitiveDataFilter not found")
    
    @pytest.mark.unit
    def test_credit_card_pattern(self):
        """测试信用卡正则表达式模式"""
        cc_pattern = r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b'
        
        # 有效卡号
        assert re.search(cc_pattern, "1234-5678-9012-3456")
        assert re.search(cc_pattern, "1234 5678 9012 3456")
        assert re.search(cc_pattern, "1234567890123456")
        
        # 无效卡号
        assert not re.search(cc_pattern, "1234-5678-9012")
        assert not re.search(cc_pattern, "abcd-efgh-ijkl-mnop")


class TestSSNMasking:
    """测试SSN掩码"""
    
    @pytest.mark.unit
    def test_mask_ssn(self):
        """测试SSN掩码"""
        try:
            from python_implementations.07_security_compliance.01_data_masking.sensitive_data_filter import SensitiveDataFilter
            
            filter = SensitiveDataFilter(mask_ssn=True)
            result = filter.mask_string("123-45-6789")
            
            # 验证SSN已被掩码
            assert result != "123-45-6789"
            assert result.endswith("6789") or "***" in result
        except ImportError:
            pytest.skip("SensitiveDataFilter not found")
    
    @pytest.mark.unit
    def test_ssn_pattern(self):
        """测试SSN正则表达式模式"""
        ssn_pattern = r'\b\d{3}-\d{2}-\d{4}\b'
        
        # 有效SSN
        assert re.search(ssn_pattern, "123-45-6789")
        
        # 无效SSN
        assert not re.search(ssn_pattern, "12-345-6789")
        assert not re.search(ssn_pattern, "123456789")


class TestPhoneMasking:
    """测试电话号码掩码"""
    
    @pytest.mark.unit
    def test_mask_phone(self):
        """测试电话号码掩码"""
        try:
            from python_implementations.07_security_compliance.01_data_masking.sensitive_data_filter import SensitiveDataFilter
            
            filter = SensitiveDataFilter(mask_phone=True)
            result = filter.mask_string("123-456-7890")
            
            # 验证电话已被掩码
            assert result != "123-456-7890"
        except ImportError:
            pytest.skip("SensitiveDataFilter not found")
    
    @pytest.mark.unit
    def test_phone_pattern(self):
        """测试电话号码正则表达式模式"""
        phone_pattern = r'\b\d{3}[-\s]?\d{3}[-\s]?\d{4}\b'
        
        # 有效电话
        assert re.search(phone_pattern, "123-456-7890")
        assert re.search(phone_pattern, "123 456 7890")
        assert re.search(phone_pattern, "1234567890")


class TestIPAddressMasking:
    """测试IP地址掩码"""
    
    @pytest.mark.unit
    def test_mask_ipv4(self):
        """测试IPv4掩码"""
        try:
            from python_implementations.07_security_compliance.01_data_masking.sensitive_data_filter import SensitiveDataFilter
            
            filter = SensitiveDataFilter(mask_ip=True)
            result = filter.mask_string("192.168.1.100")
            
            # 验证IP已被掩码
            assert result != "192.168.1.100"
            assert "***" in result or "*" in result
        except ImportError:
            pytest.skip("SensitiveDataFilter not found")
    
    @pytest.mark.unit
    def test_ipv4_pattern(self):
        """测试IPv4正则表达式模式"""
        ipv4_pattern = r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b'
        
        # 有效IPv4
        assert re.search(ipv4_pattern, "192.168.1.1")
        assert re.search(ipv4_pattern, "10.0.0.1")
        
        # 无效IPv4 (模式无法完全验证合法性,但可以匹配格式)
        assert re.search(ipv4_pattern, "999.999.999.999")  # 虽然非法,但匹配格式


class TestDictFiltering:
    """测试字典过滤"""
    
    @pytest.mark.unit
    def test_mask_dict_simple(self):
        """测试简单字典掩码"""
        try:
            from python_implementations.07_security_compliance.01_data_masking.sensitive_data_filter import SensitiveDataFilter
            
            filter = SensitiveDataFilter(mask_email=True)
            data = {"email": "user@example.com", "name": "John"}
            result = filter.mask_dict(data)
            
            # 验证邮箱已被掩码
            assert result["email"] != "user@example.com"
            # 验证name未被掩码
            assert result["name"] == "John"
        except ImportError:
            pytest.skip("SensitiveDataFilter not found")
    
    @pytest.mark.unit
    def test_mask_dict_nested(self):
        """测试嵌套字典掩码"""
        try:
            from python_implementations.07_security_compliance.01_data_masking.sensitive_data_filter import SensitiveDataFilter
            
            filter = SensitiveDataFilter(mask_email=True)
            data = {
                "user": {
                    "email": "user@example.com",
                    "name": "John"
                }
            }
            result = filter.mask_dict(data)
            
            # 验证嵌套邮箱已被掩码
            assert result["user"]["email"] != "user@example.com"
            assert result["user"]["name"] == "John"
        except ImportError:
            pytest.skip("SensitiveDataFilter not found")
    
    @pytest.mark.unit
    def test_mask_dict_list(self):
        """测试包含列表的字典掩码"""
        try:
            from python_implementations.07_security_compliance.01_data_masking.sensitive_data_filter import SensitiveDataFilter
            
            filter = SensitiveDataFilter(mask_email=True)
            data = {
                "contacts": [
                    {"email": "john@example.com"},
                    {"email": "jane@test.com"}
                ]
            }
            result = filter.mask_dict(data)
            
            # 验证列表中的邮箱都被掩码
            assert result["contacts"][0]["email"] != "john@example.com"
            assert result["contacts"][1]["email"] != "jane@test.com"
        except ImportError:
            pytest.skip("SensitiveDataFilter not found")


class TestPerformance:
    """性能测试"""
    
    @pytest.mark.unit
    @pytest.mark.slow
    def test_filter_performance(self, benchmark_threshold):
        """测试过滤器性能"""
        try:
            from python_implementations.07_security_compliance.01_data_masking.sensitive_data_filter import SensitiveDataFilter
            import time
            
            filter = SensitiveDataFilter(
                mask_email=True,
                mask_credit_card=True,
                mask_ssn=True
            )
            
            text = "Email: user@example.com, Card: 1234-5678-9012-3456, SSN: 123-45-6789"
            
            # 测试1000次过滤
            start = time.time()
            for _ in range(1000):
                filter.mask_string(text)
            elapsed = time.time() - start
            
            # 平均每次应该在1ms以内
            avg_time = elapsed / 1000
            assert avg_time < 0.001, f"Average filter time {avg_time*1000}ms exceeds 1ms"
        except ImportError:
            pytest.skip("SensitiveDataFilter not found")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

