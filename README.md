# antiX USB Setup - Project Notes

## 🎉 Current Status: USB BOOTS!

The USB is now bootable on the Thelio Mira desktop. SSH is working.

## 📍 Location
- **GitHub**: https://github.com/jonatse/antiX-setup
- **SSH IP**: 192.168.1.100
- **SSH User**: jonathan / password: 0000
- **Root Password**: root

## ✅ Completed Setup

### Boot Configuration
- GRUB installed on root partition (sda2)
- Boot from "antiX-26 - Boot from root" option
- Read-write mode enabled (rw instead of ro)
- Disabled CPU cores 8 and 9 (isolcpus=8,9) to avoid build issues
- Partition layout:
  - sda1: EFI (512MB)
  - sda2: Root (60GB) - antiX installed here
  - sda3: /home (1.7TB) - persistence
  - sda4: /storage (111GB)

### Software Installed
- ✅ NVIDIA driver (nvidia-driver) - built for 6.6 kernel
- ✅ I2P daemon (i2pd)
- ✅ Kilo CLI (@anthropic-ai/claude-code)
- ✅ NPM packages

### SSH Access
- SSH server running
- User "jonathan" created with password "0000"
- Root login enabled

## 🚧 Still To Do / Verify

### 1. NVIDIA Driver
The driver was installed but had build issues with the 5.10 kernel. It should work with the 6.6 kernel. Verify with:
```bash
nvidia-smi
```

### 2. Ollama (AI models)
Need to install zstd first, then Ollama:
```bash
apt-get install -y zstd
curl -fsSL https://ollama.com/install.sh | sh
```

### 3. TUI Apps
Install:
```bash
apt-get install -y ranger btop w3m micro ncmpcpp weechat chafa lazygit
```

### 4. QEMU/KVM
Try:
```bash
apt-get install -y qemu-system-x86 virt-manager libvirt-daemon-system
```

### 5. CPU Isolation
Reboot to activate CPU core isolation (cores 8 and 9 disabled), then verify:
```bash
cat /proc/cpuinfo | grep processor | wc -l
```
Should show 30 instead of 32.

### 6. NVIDIA CUDA
Install CUDA toolkit if needed:
```bash
apt-get install -y nvidia-cuda-toolkit
```

### 7. I2P SSH Tunnel
Configure i2pd for SSH tunnel access - edit /etc/i2pd/tunnels.conf

## 🔧 Quick SSH Commands (from laptop)
```bash
ssh jonathan@192.168.1.100
# password: 0000

# Become root
su root
# password: root
```

## 📝 Notes
- System uses runit init (not systemd)
- Uses antiX with fluxbox/icewm window managers
- No systemd - great for learning TUI and lightweight systems

## 🎯 Goal
A persistent USB that:
1. Boots into RAM (toram option)
2. Has TUI apps pre-installed
3. Runs Kilo CLI with local MCP server
4. Runs Ollama for local AI models
5. Can run QEMU VMs
6. Has I2P for SSH tunnel access remotely
7. Has NVIDIA drivers + CUDA support
8. Doesn't use systemd
