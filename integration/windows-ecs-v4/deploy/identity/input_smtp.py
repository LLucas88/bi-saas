"""Run manually in the user's terminal. Only encrypted material leaves Windows."""
import getpass
import hashlib
import json
from pathlib import Path
import subprocess
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

ROOT = Path(__file__).resolve().parents[4]
STATE = ROOT / '.local/identity-cloud-20261023'
WORKBENCH = Path('C:/Users/HUAWEI/AppData/Local/Programs/workbench/workbench.exe')
EMAIL = '2570256532@qq.com'

def main():
    print('为 BI 隔离环境配置 QQ 邮箱发信。账号：' + EMAIL)
    print('授权码将加密上传到你的 BI ECS；不保存本机明文，不输出到聊天。')
    print('本步骤只配置发信，尚不发送验证邮件，也不会修改邮箱已验证状态。')
    if input('同意后输入 YES：').strip() != 'YES':
        return
    code = ''.join(getpass.getpass('粘贴 QQ 邮箱 16 位授权码（输入不显示），然后按回车：').split())
    if not code.isascii() or not code.isalpha() or len(code) != 16:
        raise ValueError('请输入 16 位英文字母授权码，不是 QQ 登录密码')
    public = (STATE / 'smtp-transfer-public.pem').read_bytes()
    expected = (STATE / 'smtp-public.sha256').read_text().strip()
    if hashlib.sha256(public).hexdigest() != expected:
        raise ValueError('服务器公钥校验失败')
    key = serialization.load_pem_public_key(public)
    encrypted = key.encrypt(json.dumps({'email': EMAIL, 'authorization_code': code}).encode(),
        padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    path = STATE / 'smtp-input.enc'
    path.write_bytes(encrypted)
    common = ['-i', 'i-bp1et31v0kx8yi7kdptt', '-r', 'cn-hangzhou', '-o', 'json']
    with (STATE/'smtp-configure.log').open('w', encoding='utf-8') as log:
        subprocess.run([str(WORKBENCH), 'upload', str(path), '/opt/bi-identity-isolated/smtp-input.enc', '-f', *common], stdout=log, stderr=log, check=True)
    command = '''set -eu
IDENTITY_INTERNAL_BASE=http://$(docker inspect -f '{{(index .NetworkSettings.Networks "bi-identity-isolated_database").IPAddress}}' bi-identity-isolated-keycloak-1):8080/identity
export IDENTITY_INTERNAL_BASE
chmod 600 /opt/bi-identity-isolated/smtp-input.enc
python3 /opt/bi-identity-isolated/configure_smtp.py
'''
    output = subprocess.run([str(WORKBENCH), 'exec', '-c', command, '--timeout', '25', *common], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    status = json.loads(output.stdout.decode('utf-8-sig'))
    if status.get('exit_code') != 0:
        raise RuntimeError('服务器配置失败；请告诉助手排查，无需提供授权码')
    print('SMTP_CONFIGURED：已配置。请回到聊天回复“发件邮箱已配置”。')

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('未完成：' + type(exc).__name__ + '。请联系助手排查，不要提供授权码。')
        raise SystemExit(1)
