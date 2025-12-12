import { VALIDATION } from '../constants';
import { ValidationError } from './errorHandler';

// Validation Types
export interface ValidationRule {
  field: string;
  required?: boolean;
  minLength?: number;
  maxLength?: number;
  pattern?: RegExp;
  custom?: (value: any) => boolean | string;
  message?: string;
}

export interface ValidationResult {
  isValid: boolean;
  errors: ValidationError[];
}

// Validation Class
export class Validator {
  static validate(value: any, rules: ValidationRule[]): ValidationResult {
    const errors: ValidationError[] = [];

    for (const rule of rules) {
      try {
        this.validateRule(value, rule);
      } catch (error) {
        if (error instanceof ValidationError) {
          errors.push(error);
        }
      }
    }

    return {
      isValid: errors.length === 0,
      errors,
    };
  }

  static validateRule(value: any, rule: ValidationRule): void {
    const { field, required, minLength, maxLength, pattern, custom, message } = rule;

    // Required validation
    if (required && (value === null || value === undefined || value === '')) {
      throw new ValidationError(field, message || `${field} is required`);
    }

    // Skip other validations if value is empty and not required
    if (!required && (value === null || value === undefined || value === '')) {
      return;
    }

    // Min length validation
    if (minLength && typeof value === 'string' && value.length < minLength) {
      throw new ValidationError(
        field,
        message || `${field} must be at least ${minLength} characters long`
      );
    }

    // Max length validation
    if (maxLength && typeof value === 'string' && value.length > maxLength) {
      throw new ValidationError(
        field,
        message || `${field} must not exceed ${maxLength} characters`
      );
    }

    // Pattern validation
    if (pattern && typeof value === 'string' && !pattern.test(value)) {
      throw new ValidationError(
        field,
        message || `${field} format is invalid`
      );
    }

    // Custom validation
    if (custom) {
      const result = custom(value);
      if (result === false) {
        throw new ValidationError(field, message || `${field} is invalid`);
      } else if (typeof result === 'string') {
        throw new ValidationError(field, result);
      }
    }
  }

  // Common validation methods
  static validateEmail(email: string): ValidationResult {
    return this.validate(email, [
      {
        field: 'email',
        required: true,
        pattern: VALIDATION.EMAIL,
        message: 'Please enter a valid email address',
      },
    ]);
  }

  static validatePassword(password: string): ValidationResult {
    return this.validate(password, [
      {
        field: 'password',
        required: true,
        minLength: 8,
        pattern: VALIDATION.PASSWORD,
        message: 'Password must be at least 8 characters with uppercase, lowercase, number, and special character',
      },
    ]);
  }

  static validateSymbol(symbol: string): ValidationResult {
    return this.validate(symbol, [
      {
        field: 'symbol',
        required: true,
        pattern: VALIDATION.SYMBOL,
        message: 'Symbol must be 1-5 uppercase letters',
      },
    ]);
  }

  static validatePhone(phone: string): ValidationResult {
    return this.validate(phone, [
      {
        field: 'phone',
        pattern: VALIDATION.PHONE,
        message: 'Please enter a valid phone number',
      },
    ]);
  }

  static validateRequired(value: any, fieldName: string): ValidationResult {
    return this.validate(value, [
      {
        field: fieldName,
        required: true,
        message: `${fieldName} is required`,
      },
    ]);
  }

  static validateLength(value: string, fieldName: string, min?: number, max?: number): ValidationResult {
    const rules: ValidationRule[] = [];
    
    if (min) {
      rules.push({
        field: fieldName,
        minLength: min,
        message: `${fieldName} must be at least ${min} characters long`
      });
    }

    if (max) {
      rules.push({
        field: fieldName,
        maxLength: max,
        message: `${fieldName} must not exceed ${max} characters`
      });
    }

    return this.validate(value, rules);
  }
}

// Form Validation Hook
export const useFormValidation = () => {
  const validateForm = (data: Record<string, any>, rules: Record<string, ValidationRule[]>): ValidationResult => {
    const allErrors: ValidationError[] = [];

    for (const [field, fieldRules] of Object.entries(rules)) {
      const value = data[field];
      const result = Validator.validate(value, fieldRules);
      
      if (!result.isValid) {
        allErrors.push(...result.errors);
      }
    }

    return {
      isValid: allErrors.length === 0,
      errors: allErrors,
    };
  };

  const validateField = (value: any, rules: ValidationRule[]): ValidationResult => {
    return Validator.validate(value, rules);
  };

  return {
    validateForm,
    validateField,
    validateEmail: Validator.validateEmail,
    validatePassword: Validator.validatePassword,
    validateSymbol: Validator.validateSymbol,
    validatePhone: Validator.validatePhone,
    validateRequired: Validator.validateRequired,
    validateLength: Validator.validateLength,
  };
};

// Predefined Validation Rules
export const VALIDATION_RULES = {
  EMAIL: [
    {
      field: 'email',
      required: true,
      pattern: VALIDATION.EMAIL,
      message: 'Please enter a valid email address',
    },
  ],
  
  PASSWORD: [
    {
      field: 'password',
      required: true,
      minLength: 8,
      pattern: VALIDATION.PASSWORD,
      message: 'Password must be at least 8 characters with uppercase, lowercase, number, and special character',
    },
  ],
  
  SYMBOL: [
    {
      field: 'symbol',
      required: true,
      pattern: VALIDATION.SYMBOL,
      message: 'Symbol must be 1-5 uppercase letters',
    },
  ],
  
  USERNAME: [
    {
      field: 'username',
      required: true,
      minLength: 3,
      maxLength: 20,
      pattern: /^[a-zA-Z0-9_]+$/,
      message: 'Username must be 3-20 characters (letters, numbers, underscore)',
    },
  ],
  
  FULL_NAME: [
    {
      field: 'fullName',
      required: true,
      minLength: 2,
      maxLength: 50,
      pattern: /^[a-zA-Z\s]+$/,
      message: 'Full name must be 2-50 characters (letters only)',
    },
  ],
  
  PHONE: [
    {
      field: 'phone',
      pattern: VALIDATION.PHONE,
      message: 'Please enter a valid phone number',
    },
  ],
} as const;
