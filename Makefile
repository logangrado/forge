install-hooks:
	ln -sf ../../hooks/pre-commit .git/hooks/pre-commit
	chmod +x hooks/pre-commit
	@echo "Git hooks installed."
